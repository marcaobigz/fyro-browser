"""Gera os ícones do Bizu (paleta Elétrico) em bizu/icones/.

Uso: ferramentas\\py\\Scripts\\python.exe bizu\\gerar_icones.py
Para usar a sua logo: salve um PNG quadrado (1024x1024, fundo transparente) em
bizu/logo.png e, se quiser a versão para as Configurações, um SVG em bizu/logo.svg.
Sem esses arquivos, desenha a logo provisória (o "b" com o ponto azul).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

AMARELO = (255, 195, 0, 255)   # #FFC300
AZUL = (47, 107, 255, 255)     # #2F6BFF
ESCURO = (23, 23, 26, 255)     # #17171A
FONTE = r"C:\Windows\Fonts\seguibl.ttf"   # Segoe UI Black
SAIDA = Path(__file__).resolve().parent / "icones"
G = 1024  # desenha grande e reduz, para as bordas ficarem lisas


def logo(cor_fundo=AMARELO, cor_letra=ESCURO, cor_ponto=AZUL, margem=0.0):
    img = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = int(G * margem)
    lado = G - 2 * m
    d.rounded_rectangle([m, m, m + lado, m + lado], radius=int(lado * 0.24), fill=cor_fundo)
    fonte = ImageFont.truetype(FONTE, int(lado * 0.78))
    caixa = d.textbbox((0, 0), "b", font=fonte)
    larg, alt = caixa[2] - caixa[0], caixa[3] - caixa[1]
    x = m + (lado - larg) / 2 - caixa[0] - lado * 0.05
    y = m + (lado - alt) / 2 - caixa[1]
    d.text((x, y), "b", font=fonte, fill=cor_letra)
    r = lado * 0.085
    cx, cy = m + lado * 0.76, m + lado * 0.70
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=cor_ponto)
    return img


LOGO_USUARIO = Path(__file__).resolve().parent / "logo.png"
LOGO_SVG_USUARIO = Path(__file__).resolve().parent / "logo.svg"

SVG_PROVISORIO = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
<rect width="24" height="24" rx="5.8" fill="#FFC300"/>
<text x="10.6" y="18.4" text-anchor="middle" font-family="Segoe UI Black, Arial Black, sans-serif" font-weight="900" font-size="18.7" fill="#17171A">b</text>
<circle cx="18.2" cy="16.8" r="2" fill="#2F6BFF"/>
</svg>
"""


def logo_base(margem=0.0):
    """A logo do usuário, se houver; senão a provisória."""
    if not LOGO_USUARIO.exists():
        return logo(margem=margem)
    img = Image.open(LOGO_USUARIO).convert("RGBA")
    lado = int(G * (1 - 2 * margem))
    base = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    base.alpha_composite(img.resize((lado, lado), Image.LANCZOS), ((G - lado) // 2, (G - lado) // 2))
    return base


def escudo():
    img = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, G, G], radius=int(G * 0.24), fill=AZUL)
    w = G * 0.5
    x0, y0 = (G - w) / 2, G * 0.2
    pontos = [(x0 + w / 2, y0), (x0 + w, y0 + w * 0.2), (x0 + w, y0 + w * 0.62),
              (x0 + w / 2, y0 + w * 1.2), (x0, y0 + w * 0.62), (x0, y0 + w * 0.2)]
    d.polygon(pontos, fill=AMARELO)
    return img


def reduzir(img, tam):
    return img.resize((tam, tam), Image.LANCZOS)


def monocromatico():
    # Silhueta preta: quadrado com a letra vazada, como o logo mono do Chromium.
    base = logo(cor_fundo=(0, 0, 0, 255), cor_letra=(0, 0, 0, 0), cor_ponto=(0, 0, 0, 0))
    return base


def com_nome(altura, cor_texto):
    escala = 4
    h = altura * escala
    fonte = ImageFont.truetype(FONTE, int(h * 0.82))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    cx = tmp.textbbox((0, 0), "bizu", font=fonte)
    largura = h + int(h * 0.25) + (cx[2] - cx[0]) + int(h * 0.1)
    img = Image.new("RGBA", (largura, h), (0, 0, 0, 0))
    img.alpha_composite(reduzir(logo_base(), h), (0, 0))
    d = ImageDraw.Draw(img)
    d.text((h + int(h * 0.25) - cx[0], (h - (cx[3] - cx[1])) / 2 - cx[1]), "bizu", font=fonte, fill=cor_texto)
    return img.resize((largura // escala, altura), Image.LANCZOS)


def main():
    SAIDA.mkdir(exist_ok=True)
    grande = logo_base()
    for t in (16, 24, 32, 48, 64, 128, 256, 512):
        reduzir(grande, t).save(SAIDA / f"logo_{t}.png")
    if LOGO_USUARIO.exists():  # mono: a silhueta da logo do usuário em preto
        a = reduzir(grande, 22).getchannel("A")
        mono = Image.new("RGBA", (22, 22), (0, 0, 0, 255))
        mono.putalpha(a)
        mono.save(SAIDA / "logo_22_mono.png")
    else:
        reduzir(monocromatico(), 22).save(SAIDA / "logo_22_mono.png")
    reduzir(logo_base(margem=0.18), 600).save(SAIDA / "tile_600.png")
    reduzir(logo_base(margem=0.18), 176).save(SAIDA / "tile_176.png")
    esc = escudo()
    for t in (16, 32, 48, 128):
        reduzir(esc, t).save(SAIDA / f"escudo_{t}.png")
    svg = LOGO_SVG_USUARIO.read_text(encoding="utf-8") if LOGO_SVG_USUARIO.exists() else SVG_PROVISORIO
    (SAIDA / "logo.svg").write_text(svg, encoding="utf-8")
    com_nome(22, ESCURO).save(SAIDA / "nome_22.png")
    com_nome(44, ESCURO).save(SAIDA / "nome_44.png")
    com_nome(22, (255, 255, 255, 255)).save(SAIDA / "nome_22_branco.png")
    com_nome(44, (255, 255, 255, 255)).save(SAIDA / "nome_44_branco.png")
    grande.save(SAIDA / "bizu.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
    # Ícones das extensões embutidas, dentro de cada uma.
    raiz = Path(__file__).resolve().parent.parent
    for pasta, base in ((raiz / "extensao" / "icones", grande), (raiz / "escudo" / "icones", esc)):
        pasta.mkdir(exist_ok=True)
        for t in (16, 32, 48, 128):
            reduzir(base, t).save(pasta / f"{t}.png")
    print("ícones em", SAIDA)


if __name__ == "__main__":
    main()
