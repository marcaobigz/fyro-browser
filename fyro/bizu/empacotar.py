"""Monta o zip do Fyro: o navegador compilado mais as extensões embutidas.

Uso: ferramentas\\py\\Scripts\\python.exe bizu\\empacotar.py
Saída: saida\\fyro_<versão>_windows_x64.zip (e a pasta extraída ao lado, para testar).
"""
import shutil, sys, zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUILD = RAIZ / "compilar" / "build"
SAIDA = RAIZ / "saida"
EXTENSOES = {  # nome da pasta embutida -> pasta de origem, e o que não levar
    "escudo": (RAIZ / "escudo", {"node_modules"}),
    "painel": (RAIZ / "extensao", set()),
}


def main():
    zips = sorted(BUILD.glob("ungoogled-chromium_*_windows_x64.zip"), key=lambda p: p.stat().st_mtime)
    if not zips:
        sys.exit("nenhum zip compilado em " + str(BUILD))
    origem = zips[-1]
    import re
    versao = re.search(r'FYRO_VERSAO = "([^"]+)"',
                       (RAIZ / "bizu" / "aplicar.py").read_text(encoding="utf-8"))[1]
    nome = f"fyro_{versao}_windows_x64"
    pasta = SAIDA / nome
    if pasta.exists():
        shutil.rmtree(pasta)
    SAIDA.mkdir(exist_ok=True)
    with zipfile.ZipFile(origem) as z:
        z.extractall(SAIDA / "_tmp")
    interna = next((SAIDA / "_tmp").iterdir())
    shutil.move(str(interna), pasta)
    shutil.rmtree(SAIDA / "_tmp")
    for nome_ext, (fonte, ignorar) in EXTENSOES.items():
        shutil.copytree(fonte, pasta / "extensoes" / nome_ext,
                        ignore=lambda d, itens: [i for i in itens if i in ignorar])
    sys.path.insert(0, str(RAIZ / "bizu"))
    import escudo_nativo
    escudo_nativo.copiar_para(pasta)  # motor do escudo e listas, ao lado do chrome.dll
    arquivo = shutil.make_archive(str(SAIDA / nome), "zip", SAIDA, nome)
    instaladores = sorted(BUILD.glob("ungoogled-chromium_*_installer_x64.exe"),
                          key=lambda p: p.stat().st_mtime)
    if instaladores:  # o atualizador procura um arquivo terminado assim
        shutil.copy2(instaladores[-1], SAIDA / f"fyro_{versao}_instalador_x64.exe")
    print("pronto:", arquivo, f"({Path(arquivo).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
