"""Ferramentas nativas do Fyro: chrome://fyro, o painel lateral e as tarefas de fundo.

Os arquivos C++ ficam em bizu/nativo/; a página (HTML, JS e CSS) fica em
painel-nativo/ e vai para a pasta "fyro-painel" ao lado do chrome.dll, de onde o
navegador a lê (assim dá para mudar a página sem compilar de novo).
"""
import shutil
import sys
from pathlib import Path

BIZU = Path(__file__).parent
PAGINA = BIZU.parent / "painel-nativo"

ARQUIVOS = {
    "fyro_ui.h": "chrome/browser/ui/webui/fyro/fyro_ui.h",
    "fyro_ui.cc": "chrome/browser/ui/webui/fyro/fyro_ui.cc",
    "fyro_painel_lateral.h": "chrome/browser/ui/views/side_panel/fyro/fyro_painel_lateral.h",
    "fyro_painel_lateral.cc": "chrome/browser/ui/views/side_panel/fyro/fyro_painel_lateral.cc",
    "fyro_pagina.h": "chrome/renderer/fyro_pagina.h",
    "fyro_pagina.cc": "chrome/renderer/fyro_pagina.cc",
}

TROCAS = {
    # O assistente Gemini (Glic) do Google não roda no Fyro.
    "chrome/browser/extensions/component_loader.cc": [
        ("  if (IsApiGlicPrivateEnabled()) {", "  if (false) {  // Fyro: sem o Gemini do Google"),
    ],
    # Escudo dentro das páginas (esconder anúncios), sem extensão.
    "chrome/renderer/BUILD.gn": [
        ('''    "chrome_content_renderer_client.cc",
    "chrome_content_renderer_client.h",
''', '''    "chrome_content_renderer_client.cc",
    "chrome_content_renderer_client.h",
    "fyro_pagina.cc",
    "fyro_pagina.h",
'''),
    ],
    "chrome/renderer/chrome_content_renderer_client.cc": [
        ('#include "chrome/renderer/chrome_content_renderer_client.h"\n',
         '#include "chrome/renderer/chrome_content_renderer_client.h"\n\n#include "chrome/renderer/fyro_pagina.h"\n'),
        ('''void ChromeContentRendererClient::RunScriptsAtDocumentStart(
    content::RenderFrame* render_frame) {
''', '''void ChromeContentRendererClient::RunScriptsAtDocumentStart(
    content::RenderFrame* render_frame) {
  fyro::RodarEscudoNaPagina(render_frame);  // Fyro
'''),
    ],
    # O escudo nativo fica no caminho dos pedidos mesmo sem extensão nenhuma.
    "extensions/browser/api/web_request/web_request_api.cc": [
        # As quatro portas do "proxy" de pedidos ficam sempre abertas, como no
        # modo de teste do próprio Chromium.
        ("TODAS", ('''base::FeatureList::IsEnabled(
          extensions_features::kForceWebRequestProxyForTest)''',
                   '''true /* Fyro: o escudo nativo vê todos os pedidos */''', 4)),
    ],
    # Os arquivos novos entram na compilação.
    "chrome/browser/ui/webui/BUILD.gn": [
        ('''    "chrome_untrusted_web_ui_configs.cc",
    "chrome_web_ui_configs.cc",
  ]''', '''    "chrome_untrusted_web_ui_configs.cc",
    "chrome_web_ui_configs.cc",
    "fyro/fyro_ui.cc",
    "fyro/fyro_ui.h",
  ]'''),
    ],
    "chrome/browser/ui/views/side_panel/BUILD.gn": [
        ('''    "bookmarks/bookmarks_side_panel_coordinator.h",
''', '''    "bookmarks/bookmarks_side_panel_coordinator.h",
    "fyro/fyro_painel_lateral.cc",
    "fyro/fyro_painel_lateral.h",
'''),
    ],
    # chrome://fyro e chrome://fyro.top-chrome.
    "chrome/browser/ui/webui/chrome_web_ui_configs.cc": [
        ('#include "chrome/browser/ui/webui/ungoogled_first_run.h"',
         '#include "chrome/browser/ui/webui/ungoogled_first_run.h"\n#include "chrome/browser/ui/webui/fyro/fyro_ui.h"'),
        ("  map.AddWebUIConfig(std::make_unique<UngoogledFirstRunUIConfig>());",
         "  map.AddWebUIConfig(std::make_unique<UngoogledFirstRunUIConfig>());\n  fyro::RegistrarPaginas(map);  // Fyro"),
    ],
    # Aviso de golpe antes de abrir o site.
    "chrome/browser/chrome_content_browser_client_navigation_throttles.cc": [
        ('#include "chrome/browser/chrome_content_browser_client_navigation_throttles.h"\n',
         '#include "chrome/browser/chrome_content_browser_client_navigation_throttles.h"\n\n'
         '#include "chrome/browser/ui/webui/fyro/fyro_ui.h"\n'),
        ('''void CreateAndAddChromeThrottlesForNavigation(
    content::NavigationThrottleRegistry& registry) {
''', '''void CreateAndAddChromeThrottlesForNavigation(
    content::NavigationThrottleRegistry& registry) {
  fyro::TalvezBarrarGolpe(registry);  // Fyro
'''),
    ],
    # O painel lateral e o botão na barra.
    "chrome/browser/ui/browser_window/internal/browser_window_features.cc": [
        ('''  bookmarks_side_panel_coordinator_ =
      GetUserDataFactory().CreateInstance<BookmarksSidePanelCoordinator>(
          *browser, browser->GetUnownedUserDataHost(), *side_panel_registry_);
''', '''  bookmarks_side_panel_coordinator_ =
      GetUserDataFactory().CreateInstance<BookmarksSidePanelCoordinator>(
          *browser, browser->GetUnownedUserDataHost(), *side_panel_registry_);
  fyro::RegistrarPainelLateral(*side_panel_registry_);  // Fyro
'''),
        ('#include "chrome/browser/ui/views/side_panel/bookmarks/bookmarks_side_panel_coordinator.h"',
         '#include "chrome/browser/ui/views/side_panel/bookmarks/bookmarks_side_panel_coordinator.h"\n'
         '#include "chrome/browser/ui/views/side_panel/fyro/fyro_painel_lateral.h"'),
    ],
    "chrome/browser/ui/browser_actions.cc": [
        ('''void BrowserActions::InitializeSidePanelActions() {
  Profile* const profile = base::to_address(profile_);
  BrowserWindowInterface* const bwi = base::to_address(bwi_);
''', '''void BrowserActions::InitializeSidePanelActions() {
  Profile* const profile = base::to_address(profile_);
  BrowserWindowInterface* const bwi = base::to_address(bwi_);

  // Fyro: o painel do Fyro (na vaga do Feed, que o computador não usa).
  root_action_item_->AddChild(
      SidePanelAction(SidePanelEntryId::kFeed, IDS_SHORT_PRODUCT_NAME,
                      IDS_SHORT_PRODUCT_NAME, kSpeedIcon,
                      kActionSidePanelShowFeed, bwi, true)
          .Build());
'''),
    ],
}


def copiar_pagina(destino):
    """Copia a página para destino/fyro-painel; devolve os arquivos, relativos a destino."""
    alvo = Path(destino) / "fyro-painel"
    if alvo.exists():
        shutil.rmtree(alvo)
    shutil.copytree(PAGINA, alvo)
    return sorted(p.relative_to(destino) for p in alvo.rglob("*") if p.is_file())


def aplicar(src, original):
    for nome, rel in ARQUIVOS.items():
        origem, destino = BIZU / "nativo" / nome, src / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        # copy (não copy2): com a data antiga o ninja não recompila.
        if not destino.exists() or destino.read_bytes() != origem.read_bytes():
            shutil.copy(origem, destino)
    for rel, pares in TROCAS.items():
        t = original(rel).read_text(encoding="utf-8")
        for a, b in pares:
            if a == "TODAS":  # trocar todas as vezes, conferindo quantas são
                a, b, vezes = b
                if t.count(a) != vezes:
                    sys.exit(f"nativo: esperava {vezes}x em {rel}: {a[:70]}")
                t = t.replace(a, b)
                continue
            if t.count(a) != 1:
                sys.exit(f"nativo: não achei uma única vez em {rel}: {a[:70]}")
            t = t.replace(a, b)
        if (src / rel).read_text(encoding="utf-8") != t:
            (src / rel).write_text(t, encoding="utf-8")
    print("ferramentas nativas: chrome://fyro, painel lateral e aviso de golpe")
