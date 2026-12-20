"""Testa os modos do Fyro: o painel troca o modo e o navegador aplica cor, claro/escuro,
abas verticais e barra de favoritos. Uso: python testes/testar_modos.py (com BIZU_EMBUTIDAS=1)."""
import http.server, tempfile, threading, time
from cdp import Navegador

falhas = 0
def confere(nome, ok, info=""):
    global falhas
    falhas += not ok
    print("OK   " if ok else "FALHA", nome, info)

ESPERADO = {  # modo: (variante, esquema, abas verticais, barra de favoritos)
    "gamer": (3, 2, False, True),
    "clean": (2, 0, False, False),
    "work": (2, 0, True, True),
    "default": (1, 0, False, True),
}
class Arquivo(http.server.BaseHTTPRequestHandler):  # 1 MB para medir a velocidade
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", str(2**20))
        self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(b"x" * 2**20)
    def log_message(self, *a): pass
servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Arquivo)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
URL_MB = f"http://127.0.0.1:{servidor.server_port}/mb"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    nav = Navegador(perfil, [])
    try:
        sw = nav.achar("fundo.js", "service_worker")
        time.sleep(2)
        pg = nav.achar("about:blank", "page")
        def pref(nome):  # lê na página chrome://prefs-internals, que mostra todas as preferências
            pg.cmd("Page.navigate", url="chrome://prefs-internals"); time.sleep(1)
            v = pg.js("return JSON.parse(document.body.innerText)")
            for parte in nome.split("."):
                v = v.get(parte) if isinstance(v, dict) else None
            return v.get("value") if isinstance(v, dict) and "metadata" in v else v
        for modo, (variante, esquema, verticais, barra) in ESPERADO.items():
            r = sw.js(f"return (await (await fetch('https://fyro-escudo.invalid/modo?nome={modo}')).json()).modo")
            time.sleep(1)
            obtido = (pref("browser.theme.color_variant2"), pref("browser.theme.color_scheme2"),
                      pref("vertical_tabs.enabled"), pref("bookmark_bar.show_on_all_tabs"))
            confere(f"modo {modo}", r == modo and obtido == (variante, esquema, verticais, barra), f"{r} {obtido}")
        confere("cor do tema é o azul Fyro", pref("browser.theme.user_color2") == 0xFF2F6BFF - 2**32, pref("browser.theme.user_color2"))
        # Limite de rede: 2 Mbps (250 KB/s) faz 1 MB levar uns 4 s; sem limite, bem menos de 1 s.
        medir = lambda: sw.js(f"const t=performance.now(); await (await fetch('{URL_MB}?'+Math.random())).arrayBuffer(); return (performance.now()-t)/1000")
        pg.cmd("Page.navigate", url="about:blank"); time.sleep(1)
        sw.js("await fetch('https://fyro-escudo.invalid/modo?nome=gamer&rede=2')"); time.sleep(1)
        lento = medir()
        confere("limite de rede de 2 Mbps no Gamer", 3 <= lento <= 8, f"{lento:.1f} s")
        sw.js("await fetch('https://fyro-escudo.invalid/modo?nome=default')"); time.sleep(1)
        rapido = medir()
        confere("sem limite fora do Gamer", rapido < 1.5, f"{rapido:.1f} s")
        sw.js("await fetch('https://fyro-escudo.invalid/modo?rede=0')")
        jogo = sw.js("return (await (await fetch('https://fyro-escudo.invalid/jogo?recuar=1')).json()).jogo")
        confere("detector de jogo responde (sem jogo aberto no teste)", jogo is False, jogo)
        # Jogo simulado: prioridade baixa e teto de CPU de 2% nas abas.
        aba = nav.achar("about:blank", "page")
        aba.cmd("Page.navigate", url="data:text/html,<script>setInterval(()=>{const f=performance.now()+40;while(performance.now()<f);},50)</script>")
        time.sleep(2)
        import json, urllib.request
        from cdp import Sessao
        raiz = Sessao(json.load(urllib.request.urlopen(f"http://127.0.0.1:{nav.porta}/json/version"))["webSocketDebuggerUrl"])
        def cpu_das_abas():
            info = raiz.cmd("SystemInfo.getProcessInfo")["processInfo"]
            return {i["id"]: i["cpuTime"] for i in info if i["type"] == "renderer"}
        import ctypes
        def prioridades(pids):
            k = ctypes.windll.kernel32; r = set()
            for pid in pids:
                h = k.OpenProcess(0x1000, False, pid)
                if h: r.add(k.GetPriorityClass(h)); k.CloseHandle(h)
            return r
        a0 = cpu_das_abas(); time.sleep(3); a1 = cpu_das_abas()
        livre = max(a1[i] - a0.get(i, 0) for i in a1)
        sw.js("await fetch('https://fyro-escudo.invalid/jogo?recuar=1&cpu=2&simular=1')"); time.sleep(1)
        baixa = prioridades(a1)
        b0 = cpu_das_abas(); time.sleep(3); b1 = cpu_das_abas()
        presa = max(b1[i] - b0.get(i, 0) for i in b1)
        confere("jogo: abas com prioridade abaixo do normal", baixa == {0x4000}, baixa)
        confere("jogo: teto de CPU segura a aba", presa < livre / 2, f"livre {livre:.2f} s, com teto {presa:.2f} s em 3 s")
        sw.js("await fetch('https://fyro-escudo.invalid/jogo?recuar=1&cpu=2')"); time.sleep(1)
        confere("fim do jogo: prioridade normal de volta", prioridades(cpu_das_abas()) == {0x20}, prioridades(cpu_das_abas()))
        ping = sw.js("return (await (await fetch('https://fyro-escudo.invalid/modo')).json())")
        confere("painel lê modo e rede", ping == {"modo": "default", "rede": 0}, ping)
    finally:
        nav.fechar()
print("falhas:", falhas)
raise SystemExit(bool(falhas))
