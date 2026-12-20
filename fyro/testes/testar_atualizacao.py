"""Testa as atualizações do Fyro com um servidor local: o navegador acha a versão
nova, baixa e roda o instalador (um de mentira, que só deixa uma marca), e troca
as listas do escudo pelas baixadas. Uso: python testes/testar_atualizacao.py"""
import http.server, json, os, pathlib, tempfile, threading, time
from cdp import Navegador

falhas = 0
def confere(nome, ok, info=""):
    global falhas
    falhas += not ok
    print("OK   " if ok else "FALHA", nome, info)

AQUI = pathlib.Path(__file__).parent
INSTALADOR = (AQUI / "ferramentas" / "instalador_falso.exe").read_bytes()
LISTA = ("[Adblock Plus 2.0]\n! Lista de teste do Fyro\n" + "! ...\n" * 300 + "/fyro-teste-anuncio.js\n").encode()

class Servidor(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        porta = self.server.server_port
        if self.path == "/releases.json":
            corpo = json.dumps({"tag_name": "v159.0.8154.999999", "assets": [
                {"name": "notas.txt", "browser_download_url": f"http://127.0.0.1:{porta}/nada"},
                {"name": "fyro_159.0.8154.999999_instalador_x64.exe", "browser_download_url": f"http://127.0.0.1:{porta}/instalador.exe"}]}).encode()
        elif self.path == "/instalador.exe":
            corpo = INSTALADOR
        elif self.path.startswith("/listas/"):
            corpo = LISTA
        else:
            corpo = b"ok"
        self.send_response(200); self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(corpo)
    def log_message(self, *a): pass

servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{servidor.server_port}"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    marca = pathlib.Path(perfil) / "marca.txt"
    os.environ["FYRO_TESTE_MARCA"] = str(marca)
    nav = Navegador(perfil, [f"--fyro-atualizacoes={BASE}/releases.json", f"--fyro-listas={BASE}/listas/"])
    try:
        bg = nav.achar("src/escudo.js", "service_worker")
        pg = nav.achar("about:blank", "page")
        pg.cmd("Page.navigate", url=f"{BASE}/pagina"); time.sleep(1)
        for _ in range(40):
            estado = bg.js("return await (await fetch('https://fyro-escudo.invalid/estado?site=x')).json()")
            if estado.get("versao_nova") and (pathlib.Path(perfil) / "escudo-listas" / "atualizado").exists():
                break
            time.sleep(1)
        confere("acha a versão nova, baixa e roda o instalador", marca.exists() and "--do-not-launch-chrome" in marca.read_text(), marca.exists() and marca.read_text())
        confere("avisa que a versão nova está pronta", estado.get("versao_nova") == "159.0.8154.999999", estado)
        listas = sorted(p.name for p in (pathlib.Path(perfil) / "escudo-listas").glob("*.txt"))
        confere("listas baixadas na pasta do usuário", len(listas) == 8, listas)
        time.sleep(3)  # o motor é montado de novo com as listas novas
        r = pg.js(f"try{{await fetch('{BASE}/fyro-teste-anuncio.js?'+Math.random());return 'passou'}}catch(e){{return 'bloqueado'}}")
        confere("regra da lista nova já vale", r == "bloqueado", r)
        r = pg.js(f"try{{await fetch('{BASE}/normal.js');return 'passou'}}catch(e){{return 'bloqueado'}}")
        confere("o resto passa", r == "passou", r)
    finally:
        nav.fechar()
print("falhas:", falhas)
raise SystemExit(bool(falhas))
