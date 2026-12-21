// Copyright 2026 BigZ Studio. Licença MPL-2.0.
//
// O painel do Fyro no painel lateral. Usa a vaga do "Feed" (SidePanelEntry
// kFeed), que o Chromium não usa no computador, para não mexer nas listas.

#include "chrome/browser/ui/views/side_panel/fyro/fyro_painel_lateral.h"

#include <memory>

#include "base/functional/bind.h"
#include "base/functional/callback.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/side_panel/side_panel_entry.h"
#include "chrome/browser/ui/side_panel/side_panel_entry_scope.h"
#include "chrome/browser/ui/side_panel/side_panel_registry.h"
#include "chrome/browser/ui/views/side_panel/side_panel_web_ui_view.h"
#include "chrome/browser/ui/webui/fyro/fyro_ui.h"
#include "chrome/browser/ui/webui/top_chrome/webui_contents_wrapper.h"
#include "chrome/grit/branded_strings.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "url/gurl.h"

using SidePanelWebUIViewT_FyroPainelUI =
    SidePanelWebUIViewT<fyro::FyroPainelUI>;
BEGIN_TEMPLATE_METADATA(SidePanelWebUIViewT_FyroPainelUI, SidePanelWebUIViewT)
END_METADATA

namespace fyro {

void RegistrarPainelLateral(SidePanelRegistry& registro) {
  registro.Register(std::make_unique<SidePanelEntry>(
      SidePanelEntry::Key(SidePanelEntry::Id::kFeed),
      base::BindRepeating([](SidePanelEntryScope& scope)
                              -> std::unique_ptr<views::View> {
        return std::make_unique<SidePanelWebUIViewT<FyroPainelUI>>(
            scope, base::RepeatingClosure(), base::RepeatingClosure(),
            std::make_unique<WebUIContentsWrapperT<FyroPainelUI>>(
                GURL(kUrlLateral),
                scope.GetBrowserWindowInterface().GetProfile(),
                IDS_SHORT_PRODUCT_NAME,
                /*esc_closes_ui=*/false));
      }),
      /*default_content_width_callback=*/base::NullCallback()));
}

}  // namespace fyro
