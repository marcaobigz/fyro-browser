"""Modos do Fyro (Default, Gamer, Clean e Work).

A preferência "fyro.modo" guarda o modo. Quando ela muda, o ThemeService aplica a cor,
o claro/escuro, as abas verticais e a barra de favoritos do modo. O painel do Fyro troca
o modo pelo endereço fyro-escudo.invalid/modo (veja escudo_nativo/fyro_escudo.cc).
Roda depois do aplicar.py ter escrito o theme_service.cc, por isso troca no arquivo atual.
"""
import sys

CC = "chrome/browser/themes/theme_service.cc"
H = "chrome/browser/themes/theme_service.h"

TROCAS = {
    CC: [
        ("""  registry->RegisterStringPref(prefs::kSavedLocalTheme, "");
}""", """  registry->RegisterStringPref(prefs::kSavedLocalTheme, "");
  registry->RegisterStringPref("fyro.modo", "default");  // Fyro: modo atual
  registry->RegisterIntegerPref("fyro.rede_mbps", 0);  // Fyro: limite de rede do Gamer
  // Fyro: ferramentas nativas (chrome/browser/ui/webui/fyro/fyro_ui.cc).
  registry->RegisterIntegerPref("fyro.dormir_min", 30);
  registry->RegisterIntegerPref("fyro.limite_ram_mb", 0);
  registry->RegisterBooleanPref("fyro.pc_fraco", false);
  registry->RegisterBooleanPref("fyro.pc_fraco_visto", false);
  registry->RegisterBooleanPref("fyro.jogo_auto", true);
  registry->RegisterIntegerPref("fyro.jogo_cpu", 25);
  registry->RegisterListPref("fyro.acordados");
  registry->RegisterDictionaryPref("fyro.economia");
  registry->RegisterDictionaryPref("fyro.relatorio_jogo");
  registry->RegisterBooleanPref("fyro.painel_fixado", false);
}"""),
        ("""void ThemeService::Init() {
  theme_helper_->DCheckCalledOnValidSequence();
""", """void ThemeService::Init() {
  theme_helper_->DCheckCalledOnValidSequence();

  // Fyro: aplica o modo quando ele muda (só então, para não desfazer ajustes da pessoa).
  fyro_modo_registrar_.Init(profile_->GetPrefs());
  fyro_modo_registrar_.Add(
      "fyro.modo", base::BindRepeating(&ThemeService::AplicarModoFyro,
                                       base::Unretained(this)));
"""),
        ("""void ThemeService::SetIsGrayscale(bool is_grayscale) {""",
         """// Fyro: cada modo é uma combinação de cor, claro/escuro, abas e barra de favoritos.
void ThemeService::AplicarModoFyro() {
  PrefService* prefs = profile_->GetPrefs();
  const std::string modo = prefs->GetString("fyro.modo");
  auto variante = ui::mojom::BrowserColorVariant::kTonalSpot;
  auto esquema = BrowserColorScheme::kSystem;
  bool abas_verticais = false;
  bool barra_de_favoritos = true;
  if (modo == "gamer") {
    variante = ui::mojom::BrowserColorVariant::kVibrant;
    esquema = BrowserColorScheme::kDark;
  } else if (modo == "clean") {
    variante = ui::mojom::BrowserColorVariant::kNeutral;
    barra_de_favoritos = false;
  } else if (modo == "work") {
    variante = ui::mojom::BrowserColorVariant::kNeutral;
    abas_verticais = true;
  }
  SetUserColorAndBrowserColorVariant(SkColorSetRGB(0x2F, 0x6B, 0xFF), variante);
  SetBrowserColorScheme(esquema);
  prefs->SetBoolean(prefs::kVerticalTabsEnabled, abas_verticais);
  prefs->SetBoolean("bookmark_bar.show_on_all_tabs", barra_de_favoritos);
}

void ThemeService::SetIsGrayscale(bool is_grayscale) {"""),
    ],
    "services/network/url_loader.cc": [
        ("""  throttling_token_ = network::ScopedThrottlingToken::MaybeCreate(
      url_request_->net_log().source().id, request.throttling_profile_id);""",
         """  // Fyro: fora do DevTools, o pedido entra no limite de rede do modo Gamer.
  throttling_token_ = network::ScopedThrottlingToken::MaybeCreate(
      url_request_->net_log().source().id,
      request.throttling_profile_id
          ? request.throttling_profile_id
          : base::UnguessableToken::Deserialize(0x46595230524544ULL,
                                                0x47414D4552ULL));"""),
    ],
    H: [
        ("  void OnUserColorPrefChanged();", "  void OnUserColorPrefChanged();\n  void AplicarModoFyro();  // Fyro"),
        ("  PrefChangeRegistrar pref_change_registrar_;",
         "  PrefChangeRegistrar pref_change_registrar_;\n  PrefChangeRegistrar fyro_modo_registrar_;  // Fyro"),
    ],
}


def aplicar(src, original):
    for rel, pares in TROCAS.items():
        caminho = src / rel
        atual = caminho.read_text(encoding="utf-8")
        # O theme_service.cc já foi reescrito pelo aplicar.py; os outros partem do original.
        t = atual if rel == CC else original(rel).read_text(encoding="utf-8")
        for a, b in pares:
            if t.count(a) != 1:
                sys.exit(f"modos: não achei uma única vez em {rel}: {a[:50]}")
            t = t.replace(a, b)
        if t != atual:  # sem mexer no arquivo à toa, para não recompilar
            caminho.write_text(t, encoding="utf-8")
    print("modos: Default, Gamer, Clean e Work")
