"""Mede quanto cada ajuste do Chromium economiza de RAM, com as mesmas 8 abas. Uso: python testes/medir_ajustes.py [rodadas]"""
import json, random, statistics, subprocess, sys, tempfile, time, collections
from cdp import Navegador, RAIZ
from comparar_ram import SITES, Bizu

EXT = f"--load-extension={RAIZ / 'extensao'},{RAIZ / 'escudo'}"
AJUSTES = {
    "padrao": [EXT],
    "sem escudo": [f"--load-extension={RAIZ / 'extensao'}"],
    "por site": [EXT, "--process-per-site"],
    "limite 4 processos": [EXT, "--renderer-process-limit=4"],
    "modo fraco do Chromium": [EXT, "--enable-low-end-device-mode"],
    "JavaScript economico": [EXT, "--js-flags=--optimize-for-size"],
    "6 abas dormindo": [EXT],
}
PS = r"""$t=Get-CimInstance Win32_Process|Select ProcessId,ParentProcessId,CommandLine;$ids=@(%d);do{$n=$ids.Count;$ids=@($ids+($t|?{$ids -contains $_.ParentProcessId}|%%{$_.ProcessId})|Select -Unique)}while($ids.Count -ne $n)
$w=@{};Get-CimInstance Win32_PerfRawData_PerfProc_Process|%%{$w[[int]$_.IDProcess]=$_.WorkingSetPrivate}
$t|?{$ids -contains $_.ProcessId}|%%{$k='navegador';if($_.CommandLine -match '--type=([\w-]+)'){$k=$Matches[1]};if($_.CommandLine -match '--extension-process'){$k='extensoes'};"$k $($w[[int]$_.ProcessId])"}"""

def partes(pid):
    soma = collections.Counter()
    for l in subprocess.check_output(["powershell", "-NoProfile", "-Command", PS % pid], text=True).splitlines():
        if len(l.split()) == 2:
            k, b = l.split(); soma[k] += int(b) / 1048576
    return {k: round(v) for k, v in soma.items()}

def medir(nome, args):
    perfil = RAIZ / f"perfil-aj-{'sem' if nome == 'sem escudo' else 'com'}"
    nav = Navegador(perfil, args)
    try:
        ctl = nav.achar("fundo.js", "service_worker"); time.sleep(10)
        for i, u in enumerate(SITES):
            ctl = nav.achar("fundo.js", "service_worker") if i % 3 == 0 else ctl
            ctl.js(f"await chrome.tabs.{'create' if i else 'update'}({{url:{json.dumps(u)}}})"); time.sleep(4)
        time.sleep(30)
        if nome == "6 abas dormindo":
            ctl.js("const t=(await chrome.tabs.query({})).filter(x=>!x.active).slice(0,6);for(const x of t)await chrome.tabs.discard(x.id)"); time.sleep(5)
        ok = ctl.js("return (await chrome.tabs.query({})).filter(t=>t.title&&t.url.startsWith('http')).length")
        p = partes(nav.p.pid)
        return {"total": sum(p.values()), "abas": ok, "partes": p}
    finally:
        nav.fechar(); time.sleep(3)

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    medir("padrao", AJUSTES["padrao"]); medir("sem escudo", AJUSTES["sem escudo"])  # aquece os perfis
    tudo = collections.defaultdict(list)
    for i in range(n):
        for nome in random.sample(list(AJUSTES), len(AJUSTES)):
            try:
                r = medir(nome, AJUSTES[nome]); tudo[nome].append(r); print(i + 1, nome, r, flush=True)
            except Exception as e:
                print(i + 1, nome, "ERRO", repr(e)[:200], flush=True)
    print("MEDIANAS", {k: statistics.median(r["total"] for r in v) for k, v in tudo.items()})
    (RAIZ / "testes/resultado_ajustes.json").write_text(json.dumps(tudo, indent=1, ensure_ascii=False), encoding="utf-8")

    # Velocidade: Speedometer 3.1 (maior é melhor)
    for q in ("padrao", "modo fraco do Chromium", "JavaScript economico", "electron"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
            nav = None
            try:
                if q == "electron":
                    nav = Bizu(perfil); time.sleep(12); ui = nav.achar("index.html")
                    ui.js("window.bizu.go('https://browserbench.org/Speedometer3.1/?startAutomatically=true')")
                else:
                    nav = Navegador(perfil, AJUSTES[q], headless=False); time.sleep(12)
                    nav.achar("about:blank", "page").cmd("Page.navigate", url="https://browserbench.org/Speedometer3.1/?startAutomatically=true")
                pg = nav.achar("browserbench.org"); nota = ""
                for _ in range(60):
                    time.sleep(5)
                    nota = pg.js("return document.querySelector('#result-number')?.textContent||''")
                    if nota: break
                print("SPEEDOMETER", q, nota, flush=True)
            except Exception as e:
                print("SPEEDOMETER", q, "ERRO", repr(e)[:200], flush=True)
            finally:
                if nav: nav.fechar()
