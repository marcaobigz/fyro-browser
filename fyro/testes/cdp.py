"""Controle mínimo do navegador (protocolo DevTools), só com a biblioteca padrão."""
import base64, json, os, socket, struct, subprocess, time, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHROME = Path(os.environ["BIZU_CHROME"]) if os.environ.get("BIZU_CHROME") else next((RAIZ / "navegador").rglob("chrome.exe"))


class Sessao:
    def __init__(self, url):
        resto = url.removeprefix("ws://")
        host, caminho = resto.split("/", 1)
        nome, porta = host.split(":")
        self.s = socket.create_connection((nome, int(porta)), timeout=30)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{caminho} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        cab = b""
        while b"\r\n\r\n" not in cab:
            cab += self.s.recv(1)
        assert b" 101 " in cab, cab
        self.n = 0

    def _ler(self, n):
        dados = b""
        while len(dados) < n:
            parte = self.s.recv(n - len(dados))
            if not parte:
                raise ConnectionError("conexão fechada")
            dados += parte
        return dados

    def _receber(self):
        texto = b""
        while True:
            a, b = self._ler(2)
            tam = b & 127
            if tam == 126:
                tam = struct.unpack(">H", self._ler(2))[0]
            elif tam == 127:
                tam = struct.unpack(">Q", self._ler(8))[0]
            corpo = self._ler(tam)
            if a & 15 in (0, 1):
                texto += corpo
                if a & 128:
                    return json.loads(texto)

    def cmd(self, metodo, **params):
        self.n += 1
        dados = json.dumps({"id": self.n, "method": metodo, "params": params}).encode()
        masc = os.urandom(4)
        t = len(dados)
        cab = bytes([0x81]) + (bytes([0x80 | t]) if t < 126 else bytes([0xFE]) + struct.pack(">H", t) if t < 65536 else bytes([0xFF]) + struct.pack(">Q", t))
        self.s.sendall(cab + masc + bytes(c ^ masc[i % 4] for i, c in enumerate(dados)))
        while True:
            r = self._receber()
            if r.get("id") == self.n:
                if "error" in r:
                    raise RuntimeError(f"{metodo}: {r['error']}")
                return r["result"]

    def js(self, codigo):
        r = self.cmd("Runtime.evaluate", expression=f"(async()=>{{{codigo}}})()", awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:800])
        return r["result"].get("value")


class Navegador:
    def __init__(self, perfil, extras=(), headless=True):
        perfil = Path(perfil)
        porta_arq = perfil / "DevToolsActivePort"
        porta_arq.unlink(missing_ok=True)
        args = [str(CHROME), f"--user-data-dir={perfil}", "--remote-debugging-port=0", "--no-first-run",
                "--no-default-browser-check",
                *([] if any(e.startswith("--fyro-") for e in extras) else ["--fyro-sem-atualizar"]), *extras, "about:blank"]
        if headless:
            args.insert(1, "--headless=new")
        self.p = subprocess.Popen(args)
        for _ in range(120):
            if porta_arq.exists() and porta_arq.read_text().strip():
                break
            time.sleep(0.5)
        self.porta = int(porta_arq.read_text().split()[0])

    def alvos(self):
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.porta}/json/list"))

    def achar(self, trecho, tipo=None, espera=20):
        fim = time.time() + espera
        while time.time() < fim:
            for a in self.alvos():
                if trecho in a["url"] and (tipo is None or a["type"] == tipo):
                    return Sessao(a["webSocketDebuggerUrl"])
            time.sleep(0.5)
        raise TimeoutError(f"{trecho}: {[(a['type'], a['url']) for a in self.alvos()]}")

    def fechar(self):
        v = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.porta}/json/version"))
        try:
            Sessao(v["webSocketDebuggerUrl"]).cmd("Browser.close")
        except ConnectionError:
            pass
        self.p.wait(30)


def painel(nav):
    """Abre chrome://fyro numa aba e devolve (sessão, pedir), em que pedir(msg, *args) conversa
    com o navegador como o painel faz."""
    v = json.load(urllib.request.urlopen(f"http://127.0.0.1:{nav.porta}/json/version"))
    Sessao(v["webSocketDebuggerUrl"]).cmd("Target.createTarget", url="chrome://fyro/", background=True)
    s = nav.achar("chrome://fyro/", "page")
    for _ in range(40):
        if s.js("return typeof window.fyroPedir === 'function'"):
            break
        time.sleep(0.25)
    def pedir(msg, *args):
        return s.js(f"return await fyroPedir({json.dumps(msg)}, ...{json.dumps(list(args))})")
    return s, pedir
