"""Testa a extensão do Bizu no ungoogled-chromium de verdade. Uso: python testes/testar.py"""
import os, http.server, tempfile, threading, time
from cdp import Navegador, RAIZ

falhas = 0
def confere(nome, ok, info=""):
    global falhas
    falhas += not ok
    print("OK   " if ok else "FALHA", nome, info)

class Pagina(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
        self.wfile.write(f"<title>{self.path}</title><script>window.x=new Uint8Array(6e7).fill(1)</script>".encode())
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    ext = RAIZ / "extensao"
    nav = Navegador(perfil, [] if os.environ.get("BIZU_EMBUTIDAS") else [f"--load-extension={ext}"])
    try:
        sw = nav.achar("fundo.js", "service_worker")
        time.sleep(4)
        ident = sw.js("return chrome.runtime.id")
        print("versão:", sw.js("return navigator.userAgent"))
        confere("lista de golpes carregada", sw.js("return (await chrome.declarativeNetRequest.getDynamicRules()).length") >= 1,
                sw.js("return (await chrome.storage.local.get('scamCount')).scamCount"))
        sw.js(f"for (const p of ['a','b']) await chrome.tabs.create({{url:'{base}/'+p, active:false}}); await chrome.tabs.create({{url:chrome.runtime.getURL('painel/painel.html')}});")
        painel = nav.achar("painel/painel.html")
        time.sleep(4)
        estado = painel.js("return (await chrome.runtime.sendMessage({tipo:'estado'})).value")
        abas = {a["title"]: a for a in estado["tabs"]}
        print(abas)
        confere("mede a RAM de cada aba", all((abas[t]["mb"] or 0) > 40 for t in ("/a", "/b")), f"total {estado['totalMb']} MB")
        confere("painel mostra a lista", painel.js("return document.querySelectorAll('#abas li').length") >= 3)

        regras = painel.js("""
          const {pickTabsToSleep:p} = await import('/lib/sleep-policy.js'); const now=1e9, m=60000;
          const t=(id,min,o={})=>({id,active:false,sleeping:false,audible:false,lastActiveAt:now-min*m,memoryMb:300,...o});
          const {effectiveRules:e,normalizeSettings:n}=await import('/lib/settings.js');
          return [p([t(1,40),t(2,5),t(3,99,{active:true}),t(4,99,{audible:true})],{sleepAfterMinutes:30,ramLimitMb:null,totalMb:0},now),
            p([t(1,10),t(2,20),t(3,1)],{sleepAfterMinutes:null,ramLimitMb:1000,totalMb:1200},now),
            e({sleepAfterMinutes:30,ramLimitMb:null,lowEndMode:true}), n({ramLimitMb:7,sleepAfterMinutes:5})]""")
        confere("regras: tempo, som e aba ativa", regras[0] == [1], regras[0])
        confere("regras: limite de RAM adormece a mais antiga", regras[1] == [2], regras[1])
        confere("regras: Modo PC fraco", regras[2] == {"sleepAfterMinutes": 5, "ramLimitMb": 1536})
        confere("regras: valor inválido é recusado", regras[3] == {"sleepAfterMinutes": 5, "ramLimitMb": None, "lowEndMode": False, "autoGame": True, "keepAwake": [], "cpuLimitPct": 25}, regras[3])

        # Finge que passaram 31 minutos para as abas a e b dormirem de verdade.
        sw = nav.achar("fundo.js", "service_worker")
        sw.js("const d=Date.now; Date.now=()=>d()+31*60000; return 1")
        ids = painel.js("return (await chrome.runtime.sendMessage({tipo:'conferir'})).value")
        dorm = painel.js("return (await chrome.tabs.query({discarded:true})).length")
        confere("abas paradas dormem de verdade", dorm >= 2, f"{dorm} dormindo, ids {ids}")
        livre = painel.js("return (await chrome.runtime.sendMessage({tipo:'estado'})).value")
        confere("RAM liberada contada", livre["freedMb"] > 80, f"{livre['freedMb']} MB; total {estado['totalMb']} -> {livre['totalMb']} MB")

        painel.js("await chrome.tabs.create({url:'http://www.golpe-teste.invalid/pagar?x=1'})")
        aviso = nav.achar("aviso/aviso.html", "page")
        time.sleep(1)
        confere("site de golpe abre o aviso", aviso.js("return document.getElementById('site').textContent") == "golpe-teste.invalid")
        fora = painel.js("return (await chrome.runtime.sendMessage({tipo:'liberarGolpe',domain:'golpe-teste.invalid'})).value")
        confere("só o aviso pode liberar", fora is False)
        aviso.js("document.getElementById('abrir').click()")
        time.sleep(2)
        confere("'Abrir mesmo assim' libera", any(a["url"].startswith("http://golpe-teste.invalid") for a in nav.alvos()),
                [a["url"] for a in nav.alvos() if a["type"] == "page"])
    finally:
        nav.fechar(); srv.shutdown()
print("falhas:", falhas)
raise SystemExit(bool(falhas))
