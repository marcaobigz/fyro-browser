"""Partes visuais do Fyro aplicadas ao código: ícones de controle, marca na nova aba, fonte.

Chamado pelo aplicar.py, que passa as funções original() e a pasta SRC.
"""
import re, sys
from pathlib import Path

from svg_para_icon import converter

BIZU = Path(__file__).resolve().parent
MARCA = BIZU / "marca"

# Ícones de controle do Fyro (bizu/marca/interface) no lugar dos do Chromium.
# "+" no fim = versão preenchida (favorito marcado).
VETORES = {
    "components/vector_icons/back_arrow_chrome_refresh_old.icon": "voltar",
    "components/vector_icons/forward_arrow_chrome_refresh_old.icon": "avancar",
    "components/vector_icons/reload_chrome_refresh_old.icon": "recarregar",
    "chrome/app/vector_icons/navigate_home_chrome_refresh_old.icon": "inicio",
    "chrome/app/vector_icons/download_toolbar_button_chrome_refresh_old.icon": "downloads",
    "chrome/app/vector_icons/browser_tools_chrome_refresh_old.icon": "menu",
    "chrome/app/vector_icons/history_old.icon": "historico",
    "chrome/app/vector_icons/settings_menu_old.icon": "configuracoes",
    "chrome/app/vector_icons/bookmarks_lists_menu_old.icon": "favoritos",
    "components/vector_icons/add_old.icon": "nova-aba",
    "components/omnibox/browser/vector_icons/star_chrome_refresh_old.icon": "favoritos",
    "components/omnibox/browser/vector_icons/star_active_chrome_refresh_old.icon": "favoritos+",
}

NTP_HTML = "chrome/browser/resources/new_tab_page/app.html"
NTP_CSS = "chrome/browser/resources/new_tab_page/app.css"
WEBUI_CSS = "ui/webui/resources/css/text_defaults_md.css"
WEBUI_GN = "ui/webui/resources/BUILD.gn"

CSS_NTP = """
/* Fyro: assinatura animada no topo da nova aba. */
#fyroMarca {
  width: min(445px, 80vw);
  margin: 72px auto 32px;
}

#fyroMarca svg {
  display: block;
  width: 100%;
  height: auto;
}
"""


def icones_vetor(src, original):
    for rel, nome in VETORES.items():
        original(rel)
        svg = (MARCA / "interface" / f"{nome.rstrip('+')}.svg").read_text(encoding="utf-8")
        (src / rel).write_text(converter(svg, preenchido=nome.endswith("+")), encoding="utf-8")
    return len(VETORES)


def svg_vento(nome):
    t = (MARCA / "vento" / nome).read_text(encoding="utf-8")
    t = re.sub(r'<rect width="890" height="200" fill="#[0-9A-Fa-f]{6}"/>', "", t, count=1)  # sem fundo
    t = re.sub(r"<\?xml[^>]*>", "", t)
    assert "`" not in t and "${" not in t
    return t.strip()


def marca_nova_aba(src, original):
    """A assinatura animada (vento no penacho) no topo da nova aba."""
    t = original(NTP_HTML).read_text(encoding="utf-8")
    alvo = "      </ntp-logo>\n"
    if alvo not in t:
        sys.exit("não achei o logo na nova aba")
    bloco = ('      <div id="fyroMarca" ?hidden="${this.logoEnabled_}">\n'
             '        ${this.theme_?.isDark ? html`' + svg_vento("fyro-escuro.svg") + '` : html`'
             + svg_vento("fyro-claro.svg") + '`}\n      </div>\n')
    (src / NTP_HTML).write_text(t.replace(alvo, alvo + bloco, 1), encoding="utf-8")
    c = original(NTP_CSS).read_text(encoding="utf-8")
    (src / NTP_CSS).write_text(c + CSS_NTP, encoding="utf-8")


def fonte_webui(src, original):
    """Fyro Sans Text nas páginas internas (Configurações, Extensões, Histórico...)."""
    t = original(WEBUI_CSS).read_text(encoding="utf-8")
    faces = ""
    for peso, arq in ((400, "FyroSansText-Regular.woff2"), (700, "FyroSansText-Bold.woff2")):
        # Servida por chrome://resources/fyro/ (as páginas internas não aceitam fonte em data:).
        destino = src / "ui/webui/resources/fyro" / arq
        destino.parent.mkdir(exist_ok=True)
        destino.write_bytes((MARCA / "fonte" / arq).read_bytes())
        faces += ("@font-face {\n  font-family: 'Fyro Sans Text';\n  font-style: normal;\n"
                  f"  font-weight: {peso};\n  src: url(//resources/fyro/{arq}) format('woff2');\n}}\n\n")
    padrao = "font-family: $i18nRaw{fontfamilyMd};"
    if padrao not in t:
        sys.exit("não achei a fonte padrão das páginas internas")
    t = t.replace(padrao, "font-family: 'Fyro Sans Text', $i18nRaw{fontfamilyMd};")
    t = t.replace("\nbody {", "\n" + faces + "body {", 1)
    (src / WEBUI_CSS).write_text(t, encoding="utf-8")
    g = original(WEBUI_GN).read_text(encoding="utf-8")
    alvo = '  input_files = [ "test_loader.html" ]\n'
    if alvo not in g:
        sys.exit("não achei a lista de arquivos das páginas internas")
    g = g.replace(alvo, '  input_files = [\n    "test_loader.html",\n    "fyro/FyroSansText-Bold.woff2",\n'
                  '    "fyro/FyroSansText-Regular.woff2",\n  ]\n', 1)
    (src / WEBUI_GN).write_text(g, encoding="utf-8")


NTP3_HTML = "chrome/browser/resources/new_tab_page_third_party/new_tab_page_third_party.html"
CSS_NTP3 = """
      body {
        flex-direction: column;
      }

      #fyroMarca {
        margin-bottom: 40px;
        width: min(445px, 80vw);
      }

      #fyroMarca svg {
        display: block;
        height: auto;
        width: 100%;
      }

      #fyroMarca .escuro {
        display: none;
      }

      @media (prefers-color-scheme: dark) {
        #fyroMarca .claro {
          display: none;
        }

        #fyroMarca .escuro {
          display: block;
        }
      }
    </style>"""


def marca_nova_aba_simples(src, original):
    """A nova aba usada quando a pesquisa não é do Google (o caso do Fyro)."""
    t = original(NTP3_HTML).read_text(encoding="utf-8")
    if "    </style>" not in t or "<cr-most-visited></cr-most-visited>" not in t:
        sys.exit("não achei a nova aba simples")
    t = t.replace("    </style>", CSS_NTP3.lstrip("\n"), 1)
    claro = svg_vento("fyro-claro.svg").replace("<svg ", '<svg class="claro" ', 1)
    escuro = svg_vento("fyro-escuro.svg").replace("<svg ", '<svg class="escuro" ', 1)
    t = t.replace("<cr-most-visited></cr-most-visited>",
                  f'<div id="fyroMarca">{claro}{escuro}</div>\n    <cr-most-visited></cr-most-visited>', 1)
    (src / NTP3_HTML).write_text(t, encoding="utf-8")


def aplicar(src, original):
    n = icones_vetor(src, original)
    marca_nova_aba(src, original)
    marca_nova_aba_simples(src, original)
    fonte_webui(src, original)
    trocas(src, original)
    print(f"ícones de controle: {n}; marca animada na nova aba; fonte Fyro Sans nas páginas internas")


# Trocas pequenas de código: (arquivo, [(procurar, trocar), ...]).
TROCAS = {
    # Botão de menu azul (#2F6BFF) com ícone branco, como no guia.
    "chrome/browser/ui/views/toolbar/browser_app_menu_button.cc": [
        ("""    return color_provider->GetColor(kColorAppMenuExpandedForegroundDefault);
  }

  return ToolbarButton::GetForegroundColor(state);""",
         """    return color_provider->GetColor(kColorAppMenuExpandedForegroundDefault);
  }

  return SK_ColorWHITE;  // Fyro: icone branco sobre o botao azul."""),
        ("""  if (type_and_severity_.severity == AppMenuIconController::Severity::kNone) {
    return std::nullopt;""",
         """  if (type_and_severity_.severity == AppMenuIconController::Severity::kNone) {
    return SkColorSetRGB(0x2F, 0x6B, 0xFF);  // Fyro: azul da marca."""),
    ],
    # Configurações sem "Você e o Google" (conta e sincronização do Google).
    "chrome/browser/resources/settings/page_visibility.ts": [
        ("""  if (!loadTimeData.getBoolean('isGuest')) {
    return undefined;
  }""",
         """  if (!loadTimeData.getBoolean('isGuest')) {
    return {people: false};  // Fyro: sem conta do Google.
  }"""),
    ],
}


def trocas(src, original):
    for rel, pares in TROCAS.items():
        t = original(rel).read_text(encoding="utf-8")
        for a, b in pares:
            if a not in t:
                sys.exit(f"não achei em {rel}: {a[:60]}")
            t = t.replace(a, b, 1)
        (src / rel).write_text(t, encoding="utf-8")
    return len(TROCAS)
