"""Baixa as listas do escudo e os recursos (scriptlets e redirecionamentos) para listas/."""
import pathlib, sys, urllib.request

PASTA = pathlib.Path(__file__).with_name("listas")
LISTAS = {
    "easylist.txt": "https://easylist.to/easylist/easylist.txt",
    "easyprivacy.txt": "https://easylist.to/easylist/easyprivacy.txt",
    "cookies.txt": "https://secure.fanboy.co.nz/fanboy-cookiemonster.txt",
    "ubo-filtros.txt": "https://ublockorigin.github.io/uAssets/filters/filters.txt",
    "ubo-privacidade.txt": "https://ublockorigin.github.io/uAssets/filters/privacy.txt",
    "ubo-desquebrar.txt": "https://ublockorigin.github.io/uAssets/filters/unbreak.txt",
    "ubo-correcoes.txt": "https://ublockorigin.github.io/uAssets/filters/quick-fixes.txt",
    "peter-lowe.txt": "https://pgl.yoyo.org/adservers/serverlist.php?hostformat=adblockplus&showintro=0&mimetype=plaintext",
}
RECURSOS = "https://raw.githubusercontent.com/brave/adblock-resources/master/dist/resources.json"

def baixar(url, destino):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=60) as r:
        destino.write_bytes(r.read())
    print(f"{destino.name}: {destino.stat().st_size // 1024} KB")

PASTA.mkdir(exist_ok=True)
falhas = 0
for nome, url in [*LISTAS.items(), ("recursos.json", RECURSOS)]:
    try:
        baixar(url, PASTA / nome)
    except Exception as e:
        falhas += 1
        print(f"{nome}: FALHOU ({e})", file=sys.stderr)
sys.exit(1 if falhas else 0)

# Os scriptlets e arquivos de troca do uBO entram no recursos.json com:
#   node recursos_ubo.mjs <pasta src do uBO> <recursos.json da Brave> listas/recursos.json
# (a pasta src vem do código-fonte de uma versão do uBlock Origin no GitHub).
