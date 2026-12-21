"""Abre o Fyro com janela, clica no botão do Fyro na barra e fotografa o painel lateral."""
import subprocess, tempfile, time
from cdp import Navegador, RAIZ
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    nav = Navegador(perfil, ["--fyro-sem-atualizar", "--window-size=1300,900"], headless=False)
    try:
        nav.achar("about:blank", "page").cmd("Page.navigate", url="https://www.uol.com.br/")
        time.sleep(32)  # o botão é fixado no primeiro tique
        print(subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RAIZ / "testes/botao.ps1"),
              "-Id", str(nav.p.pid), "-Saida", str(RAIZ / "testes/painel-lateral.png")], capture_output=True, text=True, errors="replace"))
        print([a["url"] for a in nav.alvos()])
    finally:
        nav.fechar()
