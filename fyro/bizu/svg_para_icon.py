"""Converte os ícones de traço do Fyro (SVG, grade 24) para o formato .icon do Chromium.

Aceita um <path d="..."> com M, L, H, V, A, C, Q, Z (maiúsculas e minúsculas).
"""
import re

CMDS = {
    "M": ("MOVE_TO", 2), "m": ("R_MOVE_TO", 2), "L": ("LINE_TO", 2), "l": ("R_LINE_TO", 2),
    "H": ("H_LINE_TO", 1), "h": ("R_H_LINE_TO", 1), "V": ("V_LINE_TO", 1), "v": ("R_V_LINE_TO", 1),
    "A": ("ARC_TO", 7), "a": ("R_ARC_TO", 7), "C": ("CUBIC_TO", 6), "c": ("R_CUBIC_TO", 6),
    "Q": ("QUADRATIC_TO", 4), "q": ("R_QUADRATIC_TO", 4), "Z": ("CLOSE", 0), "z": ("CLOSE", 0),
}
TOKEN = re.compile(r"[MmLlHhVvAaCcQqZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def num(v):
    s = f"{float(v):.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def caminho(d):
    """Lista de linhas .icon para um atributo d."""
    linhas, toks, i, cmd = [], TOKEN.findall(d), 0, None
    while i < len(toks):
        if toks[i] in CMDS:
            cmd = toks[i]
            i += 1
        nome, n = CMDS[cmd]
        if n == 0:
            linhas.append(f"{nome},")
            continue
        args = toks[i:i + n]
        if len(args) < n:
            raise ValueError(f"faltam números em {d!r}")
        i += n
        linhas.append(f"{nome}, " + ", ".join(num(a) for a in args) + ",")
        # Depois de um M, pares soltos são linhas (regra do SVG).
        if cmd == "M":
            cmd = "L"
        elif cmd == "m":
            cmd = "l"
    return linhas


def converter(svg, preenchido=False):
    m = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
    lado = m.group(1) if m else "24"
    d = re.search(r'<path[^>]* d="([^"]+)"', svg).group(1)
    traco = re.search(r'stroke-width="([\d.]+)"', svg)
    cab = ["// Fyro: gerado de bizu/marca/interface (BigZ Studio).", "", f"CANVAS_DIMENSIONS, {lado},"]
    corpo = caminho(d)
    if preenchido:  # preenche e depois contorna, para manter o tamanho do contorno
        return "\n".join(cab + ["FILL_RULE_NONZERO,"] + corpo + ["NEW_PATH,", f"STROKE, {traco.group(1)},"] + corpo) + "\n"
    return "\n".join(cab + [f"STROKE, {traco.group(1)},"] + corpo) + "\n"


if __name__ == "__main__":
    import sys
    print(converter(open(sys.argv[1], encoding="utf-8").read()))
