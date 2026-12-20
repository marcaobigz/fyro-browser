"""Speedometer 3.1 para várias pastas de extensão. Uso: python testes/velocidade.py rodadas nome=pasta,pasta nome=..."""
import statistics, sys, tempfile, time
from cdp import Navegador

URL = "https://browserbench.org/Speedometer3.1/?startAutomatically=true"
def nota(args):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        nav = Navegador(perfil, args, headless=False)
        try:
            time.sleep(12)
            nav.achar("about:blank", "page").cmd("Page.navigate", url=URL)
            pg = nav.achar("browserbench.org")
            for _ in range(60):
                time.sleep(5)
                if n := pg.js("return document.querySelector('#result-number')?.textContent||''"): return float(n)
        finally:
            nav.fechar()

casos = dict(a.split("=", 1) for a in sys.argv[2:])
notas = {c: [] for c in casos}
for _ in range(int(sys.argv[1])):
    for c, pastas in casos.items():
        notas[c].append(nota([f"--load-extension={pastas}"] if pastas else [])); print(c, notas[c][-1], flush=True)
print("MEDIANAS", {c: statistics.median(v) for c, v in notas.items()})
