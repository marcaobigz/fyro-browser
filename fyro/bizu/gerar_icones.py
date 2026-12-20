"""Gera os ícones do Fyro em bizu/icones/ a partir da marca em bizu/marca/.

Uso: ferramentas\\py\\Scripts\\python.exe bizu\\gerar_icones.py
A marca (harpia, aplicativo, assinatura) vem do guia de identidade da BigZ Studio.
Os SVGs são desenhados pelo próprio navegador compilado (sem fundo) e reduzidos
com o Pillow. Para trocar a marca, basta substituir os arquivos em bizu/marca/.
"""
import base64, io, sys, tempfile, time
from pathlib import Path
from PIL import Image, ImageDraw

BIZU = Path(__file__).resolve().parent
RAIZ = BIZU.parent
MARCA = BIZU / "marca"
SAIDA = BIZU / "icones"
sys.path.insert(0, str(RAIZ / "testes"))

AZUL = (47, 107, 255, 255)     # #2F6BFF
GRAFITE = "#151922"
BRANCO_FRIO = "#F0F3F8"
G = 1024


def desenhar(svgs):
    """Desenha cada SVG (texto) num PNG transparente; devolve {nome: Image}."""
    from cdp import Navegador
    feitos = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        nav = Navegador(perfil, ["--hide-scrollbars"])
        try:
            pg = nav.achar("about:blank", "page")
            pg.cmd("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
            for nome, (svg, w, h) in svgs.items():
                pg.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
                url = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
                html = (f"<html><body style='margin:0;background:transparent'>"
                        f"<img src='{url}' style='display:block;width:{w}px;height:{h}px'></body></html>")
                pg.cmd("Page.navigate", url="data:text/html;base64," + base64.b64encode(html.encode()).decode())
                time.sleep(0.6)
                png = pg.cmd("Page.captureScreenshot", format="png",
                             clip={"x": 0, "y": 0, "width": w, "height": h, "scale": 1})["data"]
                feitos[nome] = Image.open(io.BytesIO(base64.b64decode(png))).convert("RGBA")
        finally:
            nav.fechar()
    return feitos


def reduzir(img, tam):
    return img.resize((tam, tam), Image.LANCZOS)


def com_margem(img, margem):
    lado = int(G * (1 - 2 * margem))
    base = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    base.alpha_composite(reduzir(img, lado), ((G - lado) // 2, (G - lado) // 2))
    return base


def escudo():
    img = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, G, G], radius=int(G * 0.22), fill=GRAFITE)
    w = G * 0.52
    x0, y0 = (G - w) / 2, G * 0.19
    pontos = [(x0 + w / 2, y0), (x0 + w, y0 + w * 0.2), (x0 + w, y0 + w * 0.62),
              (x0 + w / 2, y0 + w * 1.2), (x0, y0 + w * 0.62), (x0, y0 + w * 0.2)]
    d.polygon(pontos, fill=AZUL)
    return img


def nome(img_assinatura, altura):
    """A assinatura (harpia + Fyro Browser) recortada, com altura fixa."""
    recorte = img_assinatura.crop(img_assinatura.getbbox())
    rw, rh = recorte.size
    return recorte.resize((round(rw * altura / rh), altura), Image.LANCZOS)


def main():
    SAIDA.mkdir(exist_ok=True)
    harpia = (MARCA / "harpia.svg").read_text(encoding="utf-8")
    mono = (MARCA / "harpia-monocromatica.svg").read_text(encoding="utf-8").replace("currentColor", "#000000")
    app = (MARCA / "aplicativo.svg").read_text(encoding="utf-8")
    assin = (MARCA / "assinatura.svg").read_text(encoding="utf-8")
    assin_branca = assin.replace(f'fill="{GRAFITE}"', f'fill="{BRANCO_FRIO}"')
    img = desenhar({
        "harpia": (harpia, G, G), "mono": (mono, G, G), "app": (app, G, G),
        "assin": (assin, 1780, 400), "assin_branca": (assin_branca, 1780, 400),
    })
    harp, apl = img["harpia"], img["app"]
    favicon = {t: Image.open(MARCA / f"favicon-{t}.png").convert("RGBA") for t in (16, 32, 48)}

    # Harpia sem fundo: dentro do navegador (Sobre, Configurações, menus).
    for t in (16, 24, 32, 48, 64, 128, 256, 512):
        (favicon[t] if t in favicon else reduzir(harp, t)).save(SAIDA / f"harpia_{t}.png")
    # Ícone do aplicativo (base grafite): atalhos, barra de tarefas, .exe.
    for t in (16, 24, 32, 48, 64, 128, 256, 512):
        reduzir(apl, t).save(SAIDA / f"app_{t}.png")
    a = reduzir(img["mono"], 22).getchannel("A")
    m = Image.new("RGBA", (22, 22), (0, 0, 0, 255))
    m.putalpha(a)
    m.save(SAIDA / "logo_22_mono.png")
    reduzir(com_margem(harp, 0.16), 600).save(SAIDA / "tile_600.png")
    reduzir(com_margem(harp, 0.16), 176).save(SAIDA / "tile_176.png")
    esc = escudo()
    (SAIDA / "logo.svg").write_text(harpia, encoding="utf-8")
    nome(img["assin"], 22).save(SAIDA / "nome_22.png")
    nome(img["assin"], 44).save(SAIDA / "nome_44.png")
    nome(img["assin_branca"], 22).save(SAIDA / "nome_22_branco.png")
    nome(img["assin_branca"], 44).save(SAIDA / "nome_44_branco.png")
    apl.save(SAIDA / "fyro.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])

    # Ícones das extensões embutidas, dentro de cada uma.
    for pasta, base, usa_favicon in ((RAIZ / "extensao" / "icones", harp, True),
                                     (RAIZ / "escudo" / "icones", esc, False)):
        pasta.mkdir(exist_ok=True)
        for t in (16, 32, 48, 128):
            (favicon[t] if usa_favicon and t in favicon else reduzir(base, t)).save(pasta / f"{t}.png")
    print("ícones em", SAIDA)


if __name__ == "__main__":
    main()
