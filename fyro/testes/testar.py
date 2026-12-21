"""Testa as ferramentas nativas do Fyro (chrome://fyro): memória das abas, abas dormindo,
economia e aviso de golpe. Uso: python testes/testar.py"""
import http.server, tempfile, threading, time
from cdp import Navegador, painel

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
    nav = Navegador(perfil, [])
    try:
        pg = nav.achar("about:blank", "page")
        print("versão:", pg.js("return navigator.userAgent"))
        sessao, pedir = painel(nav)
        confere("chrome://fyro abre o painel", sessao.js("return !!document.getElementById('abas')"))
        confere("sem extensões instaladas", "extensoes" not in str(nav.alvos()) and
                not any(a["url"].startswith("chrome-extension://") for a in nav.alvos()),
                [a["url"] for a in nav.alvos()])
        for p in ("a", "b"):
            sessao.js(f"window.open('{base}/{p}')")
        time.sleep(6)
        estado = pedir("estado")
        abas = {a["titulo"]: a for a in estado["abas"]}
        confere("lista de golpes carregada", estado["golpes"] >= 1, estado["golpes"])
        confere("mede a RAM de cada aba", all(abas.get(t, {}).get("mb", 0) > 40 for t in ("/a", "/b")),
                {t: a["mb"] for t, a in abas.items()})
        sessao.cmd("Page.bringToFront"); time.sleep(3)  # escondido, o painel não se atualiza
        confere("painel mostra a lista", sessao.js("return document.querySelectorAll('#abas li').length") >= 3)
        c = pedir("preferencias", {"dormir": 7, "limite": 999, "cpu": 10, "acordados": "www.Discord.com, x, https://spotify.com/a"})["config"]
        confere("preferências: valor inválido é recusado", (c["dormir"], c["limite"], c["cpu"]) == (30, 0, 10), c)
        confere("preferências: sites que nunca dormem", c["acordados"] == ["discord.com", "spotify.com"], c["acordados"])
        sessao.cmd("Page.bringToFront")
        antes = pedir("estado")["economia"].get("ram_mb", 0)
        dormiu = [pedir("pesada"), pedir("pesada")]
        time.sleep(1)
        estado = pedir("estado")
        dormindo = [a["titulo"] for a in estado["abas"] if a["dormindo"]]
        confere("adormecer a mais pesada, duas vezes", dormiu == [True, True] and {"/a", "/b"} <= set(dormindo), (dormiu, dormindo))
        confere("RAM liberada contada na economia", estado["economia"].get("ram_mb", 0) - antes > 80, estado["economia"])
        confere("zerar a economia", pedir("zerarEconomia") and "ram_mb" not in pedir("estado")["economia"])

        sessao.js("window.open('http://www.golpe-teste.invalid/pagar?x=1')")
        aviso = nav.achar("chrome://fyro/golpe", "page")
        time.sleep(1)
        confere("site de golpe abre o aviso", aviso.js("return document.getElementById('site').textContent") == "golpe-teste.invalid")
        confere("só o aviso pode liberar", pedir("liberarGolpe", "golpe-teste.invalid") is False)
        aviso.js("document.getElementById('abrir').click()")
        time.sleep(2)
        confere("'Abrir mesmo assim' libera", any("golpe-teste.invalid" in a["url"] and not a["url"].startswith("chrome:")
                                                  for a in nav.alvos()), [a["url"] for a in nav.alvos() if a["type"] == "page"])
    finally:
        nav.fechar(); srv.shutdown()
print("falhas:", falhas)
raise SystemExit(bool(falhas))
