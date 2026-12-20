"""Compara a RAM do protótipo com a versão Electron, com as mesmas abas.

Uso: python testes/comparar_ram.py [rodadas]
Abre janelas de verdade. Mede a memória privada em RAM (a coluna "Memória" do
Gerenciador de Tarefas) somando todos os processos de cada navegador.
"""
import json, statistics, subprocess, sys, time, urllib.request
from pathlib import Path
import cdp
from cdp import Navegador, Sessao, RAIZ

SITES = ["https://www.uol.com.br/", "https://g1.globo.com/", "https://www.terra.com.br/", "https://www.pichau.com.br/",
         "https://pt.wikipedia.org/wiki/Brasil", "https://www.youtube.com/", "https://github.com/ghostery/adblocker", "https://www.gov.br/pt-br"]
ESPERA = 45
ELECTRON = RAIZ / "bizu-electron/node_modules/electron/dist/electron.exe"
PS = """$t=Get-CimInstance Win32_Process|Select ProcessId,ParentProcessId;$ids=@(%d);do{$n=$ids.Count;$ids=@($ids+($t|?{$ids -contains $_.ParentProcessId}|%%{$_.ProcessId})|Select -Unique)}while($ids.Count -ne $n)
$m=(Get-CimInstance Win32_PerfRawData_PerfProc_Process|?{$ids -contains $_.IDProcess}|Measure-Object WorkingSetPrivate -Sum).Sum; "$m $($ids.Count)" """


class Bizu(Navegador):
    """A versão Electron, com os mesmos comandos do Navegador."""
    def __init__(self, perfil):
        arq = Path(perfil) / "DevToolsActivePort"
        arq.unlink(missing_ok=True)
        self.p = subprocess.Popen([str(ELECTRON), str(RAIZ / "bizu-electron"), f"--user-data-dir={perfil}", "--remote-debugging-port=0"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            if arq.exists() and arq.read_text().strip(): break
            time.sleep(0.5)
        self.porta = int(arq.read_text().split()[0])


def ram(pid):
    bytes_, n = subprocess.check_output(["powershell", "-NoProfile", "-Command", PS % pid], text=True).split()
    return int(bytes_) / 1048576, int(n)


def abertas(nav):
    urls = [a["url"] for a in nav.alvos() if a["type"] in ("page", "webview")]
    return sum(any(u.split("/")[2].removeprefix("www.") in x for x in urls) for u in SITES)


def rodada(qual):
    perfil = RAIZ / f"perfil-ram-{qual}"
    perfil.mkdir(exist_ok=True)
    if qual == "electron":
        nav = Bizu(perfil); ui = nav.achar("index.html")
        abrir = lambda u, nova: ui.js(f"{'window.bizu.newTab();' if nova else ''}await new Promise(r=>setTimeout(r,500));window.bizu.go({json.dumps(u)})")
    else:
        nav = Navegador(perfil, [f"--load-extension={RAIZ / 'extensao'},{RAIZ / 'escudo'}"], headless=False)
        bg = nav.achar("_generated_background_page.html")
        abrir = lambda u, nova: bg.js(f"chrome.tabs.{'create' if nova else 'update'}({{url:{json.dumps(u)}}})")
    try:
        time.sleep(12)  # tempo para as listas carregarem
        vazio = ram(nav.p.pid)[0]
        for i, u in enumerate(SITES):
            abrir(u, i > 0); time.sleep(4)
        time.sleep(ESPERA)
        total, n = ram(nav.p.pid)
        return {"vazio": round(vazio), "com_abas": round(total), "processos": n, "abas_ok": abertas(nav)}
    finally:
        nav.fechar(); time.sleep(3)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    tudo = {"electron": [], "prototipo": []}
    for i in range(n):
        for q in (["electron", "prototipo"] if i % 2 == 0 else ["prototipo", "electron"]):
            r = rodada(q); tudo[q].append(r); print(i + 1, q, r, flush=True)
    for q, rs in tudo.items():
        print(q, "mediana:", {k: statistics.median(r[k] for r in rs) for k in ("vazio", "com_abas", "processos")})
    (RAIZ / "testes/resultado_ram.json").write_text(json.dumps(tudo, indent=1))
