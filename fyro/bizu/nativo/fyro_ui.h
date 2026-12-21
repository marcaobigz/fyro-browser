// Copyright 2026 BigZ Studio. Licença MPL-2.0.
//
// Ferramentas do Fyro dentro do navegador: a página chrome://fyro (painel e
// aviso de golpe), o painel lateral, as abas que dormem, o recuo durante os
// jogos, a lista de golpes e o relatório de economia.

#ifndef CHROME_BROWSER_UI_WEBUI_FYRO_FYRO_UI_H_
#define CHROME_BROWSER_UI_WEBUI_FYRO_FYRO_UI_H_

#include <string_view>

#include "chrome/browser/ui/webui/top_chrome/top_chrome_web_ui_controller.h"
#include "content/public/browser/web_ui_controller.h"

namespace content {
class NavigationThrottleRegistry;
class WebUIConfigMap;
}  // namespace content

namespace fyro {

inline constexpr char kHost[] = "fyro";                       // chrome://fyro
inline constexpr char kHostLateral[] = "fyro.top-chrome";     // painel lateral
inline constexpr char kUrlLateral[] = "chrome://fyro.top-chrome/";

// Registra as duas páginas. Chamado uma vez, ao abrir o navegador; também
// liga as tarefas de fundo (abas, jogo, lista de golpes).
void RegistrarPaginas(content::WebUIConfigMap& map);

// Barra a navegação para um site da lista de golpes e abre o aviso.
void TalvezBarrarGolpe(content::NavigationThrottleRegistry& registry);

// chrome://fyro numa aba (painel completo e a tela de aviso de golpe).
class FyroUI : public content::WebUIController {
 public:
  explicit FyroUI(content::WebUI* web_ui);
  ~FyroUI() override;
  WEB_UI_CONTROLLER_TYPE_DECL();
};

// O mesmo painel no painel lateral, aberto pelo botão do Fyro na barra.
class FyroPainelUI : public TopChromeWebUIController {
 public:
  explicit FyroPainelUI(content::WebUI* web_ui);
  ~FyroPainelUI() override;
  // Um nome que o Chromium já conhece para as métricas (ele não é enviado).
  static constexpr std::string_view GetWebUIName() {
    return "PerformanceSidePanel";
  }
  WEB_UI_CONTROLLER_TYPE_DECL();
};

}  // namespace fyro

#endif  // CHROME_BROWSER_UI_WEBUI_FYRO_FYRO_UI_H_
