"""Edge com as mesmas abas e velocidade (Speedometer 3.1) com 3 repetições."""
import json, statistics, tempfile, time, urllib.request
from pathlib import Path
import cdp
from cdp import Navegador, Sessao, RAIZ
from comparar_ram import SITES, Bizu
from medir_ajustes import AJUSTES, partes

EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
CHROME = cdp.CHROME

def edge():
    cdp.CHROME = EDGE
    nav = Navegador(RAIZ / "perfil-edge", ["--disable-sync"])
    try:
        v = json.load(urllib.request.urlopen(f"http://127.0.0.1:{nav.porta}/json/version"))
        b = Sessao(v["webSocketDebuggerUrl"]); time.sleep(10)
        for u in SITES:
            b.cmd("Target.createTarget", url=u); time.sleep(4)
        time.sleep(30)
        p = partes(nav.p.pid)
        ok = sum(a["type"] == "page" and a["url"].startswith("http") for a in nav.alvos())
        return v["Browser"], sum(p.values()), ok, p
    finally:
        nav.fechar(); cdp.CHROME = CHROME; time.sleep(3)

edge()
for i in range(3): print("EDGE", edge(), flush=True)
notas = {}
for i in range(3):
    for q in ("padrao", "sem extensoes", "electron"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
            nav = None
            try:
                url = "https://browserbench.org/Speedometer3.1/?startAutomatically=true"
                if q == "electron":
                    nav = Bizu(perfil); time.sleep(12); nav.achar("index.html").js(f"window.bizu.go('{url}')")
                else:
                    nav = Navegador(perfil, AJUSTES["padrao"] if q == "padrao" else [], headless=False); time.sleep(12)
                    nav.achar("about:blank", "page").cmd("Page.navigate", url=url)
                pg = nav.achar("browserbench.org"); nota = ""
                for _ in range(60):
                    time.sleep(5); nota = pg.js("return document.querySelector('#result-number')?.textContent||''")
                    if nota: break
                notas.setdefault(q, []).append(float(nota)); print("SPEEDOMETER", q, nota, flush=True)
            except Exception as e: print("SPEEDOMETER", q, "ERRO", repr(e)[:200], flush=True)
            finally:
                if nav: nav.fechar()
print("MEDIANAS", {k: statistics.median(v) for k, v in notas.items()})
