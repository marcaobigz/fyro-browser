"""Transforma o código do ungoogled-chromium no Fyro: nome, pastas, ícones, tema.

Uso: ferramentas\\py\\Scripts\\python.exe bizu\\aplicar.py [pasta do código]
Pode rodar quantas vezes quiser: na primeira vez guarda os originais em
bizu/original/ e, nas seguintes, sempre parte deles.
"""
import re, shutil, sys
from pathlib import Path

BIZU = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else BIZU.parent / "compilar" / "build" / "src"
ORIGINAL = BIZU / "original"
ICONES = BIZU / "icones"
NOME = "Fyro"

TEMA = "chrome/app/theme"
ICONES_DESTINO = {
    # Ícone do aplicativo (harpia sobre base grafite): Windows, atalhos.
    f"{TEMA}/chromium/product_logo_16.png": "app_16.png",
    f"{TEMA}/chromium/product_logo_24.png": "app_24.png",
    f"{TEMA}/chromium/product_logo_48.png": "app_48.png",
    f"{TEMA}/chromium/product_logo_64.png": "app_64.png",
    f"{TEMA}/chromium/product_logo_128.png": "app_128.png",
    f"{TEMA}/chromium/product_logo_256.png": "app_256.png",
    f"{TEMA}/chromium/product_logo_22_mono.png": "logo_22_mono.png",
    f"{TEMA}/chromium/win/chromium.ico": "fyro.ico",
    f"{TEMA}/chromium/win/app_list.ico": "fyro.ico",
    f"{TEMA}/chromium/win/chromium_doc.ico": "fyro.ico",
    f"{TEMA}/chromium/win/chromium_pdf.ico": "fyro.ico",
    f"{TEMA}/chromium/win/incognito.ico": "fyro.ico",
    "chrome/installer/mini_installer/mini_installer.ico": "fyro.ico",
    "chrome/installer/setup/setup.ico": "fyro.ico",
    f"{TEMA}/chromium/win/tiles/Logo.png": "tile_600.png",
    f"{TEMA}/chromium/win/tiles/SmallLogo.png": "tile_176.png",
    # Harpia sem fundo: dentro do navegador (Sobre, menus).
    f"{TEMA}/default_100_percent/chromium/product_logo_16.png": "harpia_16.png",
    f"{TEMA}/default_100_percent/chromium/product_logo_32.png": "harpia_32.png",
    f"{TEMA}/default_200_percent/chromium/product_logo_16.png": "harpia_32.png",
    f"{TEMA}/default_200_percent/chromium/product_logo_32.png": "harpia_64.png",
    f"{TEMA}/default_100_percent/chromium/product_logo_name_22.png": "nome_22.png",
    f"{TEMA}/default_200_percent/chromium/product_logo_name_22.png": "nome_44.png",
    f"{TEMA}/default_100_percent/chromium/product_logo_name_22_white.png": "nome_22_branco.png",
    f"{TEMA}/default_200_percent/chromium/product_logo_name_22_white.png": "nome_44_branco.png",
    f"{TEMA}/chromium/product_logo.svg": "logo.svg",
    # Logo das páginas internas (Configurações, Extensões) no tema escuro.
    "ui/webui/resources/images/chrome_logo_dark.svg": "logo.svg",
}

# Textos: (arquivo, [(procurar, trocar), ...]); cada par tem de existir.
TEXTOS = {
    # Fundo do bloco no menu Iniciar: grafite da marca, não o cinza do Chromium.
    "chrome/installer/setup/generate_visual_elements_manifest_work_item.cc": [
        ("BackgroundColor='#5F6368'", "BackgroundColor='#151922'"),
    ],
    "chrome/app/theme/chromium/BRANDING": [
        ("COMPANY_FULLNAME=The Chromium Authors", "COMPANY_FULLNAME=BigZ Studio"),
        ("COMPANY_SHORTNAME=The Chromium Authors", "COMPANY_SHORTNAME=BigZ Studio"),
        ("PRODUCT_FULLNAME=Chromium", f"PRODUCT_FULLNAME={NOME}"),
        ("PRODUCT_SHORTNAME=Chromium", f"PRODUCT_SHORTNAME={NOME}"),
        ("PRODUCT_INSTALLER_FULLNAME=Chromium Installer", f"PRODUCT_INSTALLER_FULLNAME=Instalador do {NOME}"),
        ("PRODUCT_INSTALLER_SHORTNAME=Chromium Installer", f"PRODUCT_INSTALLER_SHORTNAME=Instalador do {NOME}"),
        ("The Chromium Authors. All rights reserved.", f"BigZ Studio. {NOME}, baseado no Chromium (The Chromium Authors)."),
    ],
    "chrome/install_static/chromium_install_modes.h": [
        ('kProductPathName[] = L"Chromium"', f'kProductPathName[] = L"{NOME}"'),
        ('.base_app_name = L"Chromium"', f'.base_app_name = L"{NOME}"'),
        ('.base_app_id = L"Chromium"', f'.base_app_id = L"{NOME}"'),
        ('L"ChromiumHTM"', f'L"{NOME}HTM"'),
        ('L"Chromium HTML Document"', f'L"Documento HTML do {NOME}"'),
        ('.direct_launch_url_scheme = "chromium"', f'.direct_launch_url_scheme = "{NOME.lower()}"'),
        ('L"ChromiumPDF"', f'L"{NOME}PDF"'),
        ('L"Chromium PDF Document"', f'L"Documento PDF do {NOME}"'),
    ],
}

# Escudo e painel vêm dentro do navegador como componentes (como o leitor de PDF):
# não aparecem em chrome://extensions e não podem ser desligados nem removidos.
COMPONENTES = """  if (should_disable_background_extensions) {
    return;
  }

  // Fyro: escudo e painel, na pasta "extensoes" da versao (instalado) ou ao
  // lado do chrome.exe (zip).
  for (int chave : {base::DIR_MODULE, base::DIR_EXE}) {
    base::FilePath base_dir;
    if (!base::PathService::Get(chave, &base_dir) ||
        !base::PathExists(base_dir.AppendASCII("extensoes"))) {
      continue;
    }
    for (const char* nome : {"escudo", "painel"}) {
      const base::FilePath pasta =
          base_dir.AppendASCII("extensoes").AppendASCII(nome);
      std::string erro;
      std::optional<base::DictValue> manifesto =
          file_util::LoadManifest(pasta, &erro);
      if (manifesto) {
        Add(std::move(*manifesto), pasta, /*skip_allowlist=*/true);
      } else {
        LOG(ERROR) << "Fyro: " << nome << ": " << erro;
      }
    }
    break;
  }
"""
TEXTOS["chrome/browser/extensions/component_loader.cc"] = [
    ('#include "base/path_service.h"', '#include "base/path_service.h"\n#include "base/base_paths.h"'),
    ("""  if (should_disable_background_extensions) {
    return;
  }
""", COMPONENTES),
]

# Os botões do escudo e do painel já vêm fixados na barra (uma vez).
FYRO_FIXAR = """  // Fyro: escudo e painel (componentes) aparecem fixados na barra uma vez;
  // se a pessoa desafixar, fica desafixado.
  auto fyro_fixar = [this](const ActionId& id) {
    if (profile_->IsOffTheRecord()) {
      return;
    }
    const extensions::Extension* ext =
        extensions::ExtensionRegistry::Get(profile_)
            ->enabled_extensions()
            .GetByID(id);
    bool feito = false;
    if (!ext ||
        !extensions::Manifest::IsComponentLocation(ext->location()) ||
        (extension_prefs_->ReadPrefAsBoolean(id, "fyro_fixado", &feito) &&
         feito)) {
      return;
    }
    extension_prefs_->UpdateExtensionPref(id, "fyro_fixado", base::Value(true));
    if (!IsActionPinned(id)) {
      SetActionVisibility(id, true);
    }
  };
"""
TEXTOS["chrome/browser/ui/toolbar/toolbar_actions_model.cc"] = [
    ("""  UpdateAndNotifyPinnedActionIdsChanged();
}

void ToolbarActionsModel::RemoveAction(""",
     """  UpdateAndNotifyPinnedActionIdsChanged();
""" + FYRO_FIXAR + """  fyro_fixar(action_id);
}

void ToolbarActionsModel::RemoveAction("""),
    ("""  pinned_action_ids_ = GetFilteredPinnedActionIds();
""", """  pinned_action_ids_ = GetFilteredPinnedActionIds();
""" + FYRO_FIXAR + """  for (const ActionId& id : std::vector<ActionId>(action_ids_.begin(), action_ids_.end())) {
    fyro_fixar(id);
  }
"""),
]

# Economia: recursos do Chromium que vêm desligados e o Fyro liga.
TEXTOS["components/performance_manager/features.cc"] = [
    ("BASE_FEATURE(kInfiniteTabsFreezing, base::FEATURE_DISABLED_BY_DEFAULT);",
     "BASE_FEATURE(kInfiniteTabsFreezing, base::FEATURE_ENABLED_BY_DEFAULT);  // Fyro"),
    ("BASE_FEATURE(kThrottleUnimportantFrameRate, base::FEATURE_DISABLED_BY_DEFAULT);",
     "BASE_FEATURE(kThrottleUnimportantFrameRate, base::FEATURE_ENABLED_BY_DEFAULT);  // Fyro"),
]
TEXTOS["chrome/browser/performance_manager/policies/policy_features.cc"] = [
    ("BASE_FEATURE(kTrimOnFreeze, base::FEATURE_DISABLED_BY_DEFAULT);",
     "BASE_FEATURE(kTrimOnFreeze, base::FEATURE_ENABLED_BY_DEFAULT);  // Fyro"),
]
TEXTOS["third_party/blink/common/features.cc"] = [
    ("BASE_FEATURE(kMemoryPurgeOnFreezeLimit, base::FEATURE_DISABLED_BY_DEFAULT);",
     "BASE_FEATURE(kMemoryPurgeOnFreezeLimit, base::FEATURE_ENABLED_BY_DEFAULT);  // Fyro"),
]

# Google como buscador padrão (o ungoogled-chromium troca por "No Search").
# A versão dos dados sobe para os perfis que já existem receberem a troca.
TEXTOS["third_party/search_engines_data/resources/definitions/prepopulated_engines.json"] = [
    ('''      "name": "No Search",
      "keyword": "nosearch",
      "favicon_url": "about:blank",
      "search_url": "http://{searchTerms}",
      "new_tab_url": "about:blank",''', '''      "name": "Google",
      "keyword": "google.com",
      "favicon_url": "https://www.google.com/favicon.ico",
      "search_url": "https://www.google.com/search?q={searchTerms}&ie={inputEncoding}",
      "suggest_url": "https://www.google.com/complete/search?client=chrome&q={searchTerms}",
      "image_url": "https://lens.google.com/uploadbyurl?url={imageURL}",'''),
    ('"kCurrentDataVersion": 216', '"kCurrentDataVersion": 217'),
]

# Versão do Fyro: o 4º número do Chromium vezes 100, mais a revisão do Fyro.
# Assim cada lançamento do Fyro é maior que o anterior, mesmo sem trocar o
# Chromium, e o instalador e o atualizador aceitam a troca.
FYRO_VERSAO = "1.0"
FYRO_REVISAO = 1
TEXTOS["chrome/VERSION"] = [("PATCH=58\n", f"PATCH={58 * 100 + FYRO_REVISAO}\n")]

# Identificadores do Windows próprios do Bizu, para não colidir com o Chromium.
def guid_c(texto):
    h = texto.replace("-", "")
    b = [h[i:i + 2] for i in range(16, 32, 2)]
    return ("{0x%s, 0x%s, 0x%s, {%s}}" % (h[:8], h[8:12], h[12:16], ", ".join("0x" + x for x in b))).upper().replace("0X", "0x")

GUIDS = {
    "toast_activator_clsid": "3f8d62f1-bc5e-4f40-9e59-81ca0ecbac89",
    "elevator_clsid": "ddca8fbb-1564-4b32-a635-9de3200c49f2",
    "tracing_service_clsid": "85c8f3c4-d067-4373-b5d7-5a4c9ba45194",
}
ACTIVE_SETUP = "3ca4b46c-4f6d-4767-b3ca-cd6afad2ffa7"

# Tema padrão: cor do navegador gerada a partir do azul da marca (#2F6BFF).
TEXTOS["chrome/browser/themes/theme_service.cc"] = [
    ("registry->RegisterStringPref(prefs::kCurrentThemeID,\n                               ThemeHelper::kDefaultThemeID);",
     "registry->RegisterStringPref(prefs::kCurrentThemeID,\n                               kUserColorThemeID);  // Fyro"),
    ("registry->RegisterIntegerPref(prefs::kUserColor, SK_ColorTRANSPARENT);",
     "registry->RegisterIntegerPref(prefs::kUserColor, SkColorSetRGB(0x2F, 0x6B, 0xFF));  // Fyro"),
]

# "Chromium" nos textos da interface vira "Bizu", menos o crédito aos autores.
MARCA = re.compile(r'Chromium(?! Authors|OS| OS|<ph name="END_LINK_CHROMIUM")')
GRD = "chrome/app/chromium_strings.grd"


def original(rel):
    """Devolve o conteúdo original (guardando uma cópia na primeira vez)."""
    copia = ORIGINAL / rel
    if not copia.exists():
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / rel, copia)
    return copia


COPYRIGHT_ORIGINAL = "<ex>2016</ex></ph> The Chromium Authors. All rights reserved."
COPYRIGHT_FYRO = "<ex>2016</ex></ph> BigZ Studio."


def ids_das_mensagens(caminho_grd):
    sys.path.insert(0, str(SRC / "tools" / "grit"))
    from grit import grd_reader
    from grit.node import message
    raiz = grd_reader.Parse(str(caminho_grd), debug=False, skip_validation_checks=True)
    # Todas as mensagens, em ordem, inclusive as de outras plataformas.
    return [(no.attrs["name"], no.GetCliques()[0].GetMessage().GetId())
            for no in raiz.Preorder() if isinstance(no, message.MessageNode)]


# Arquivos de mensagens (grd) e as traduções deles (xtb) onde o nome aparece.
MENSAGENS = [
    ("chrome/app/chromium_strings.grd", "chrome/app/resources/chromium_strings_*.xtb"),
    ("chrome/app/generated_resources.grd", "chrome/app/resources/generated_resources_*.xtb"),
    ("components/components_chromium_strings.grd", "components/strings/components_chromium_strings_*.xtb"),
    ("components/components_strings.grd", "components/strings/components_strings_*.xtb"),
    ("extensions/strings/extensions_strings.grd", "extensions/strings/extensions_strings_*.xtb"),
    ("components/privacy_sandbox_strings.grd", "components/strings/privacy_sandbox_strings_*.xtb"),
]


def marca_nas_mensagens():
    total, idiomas = 0, 0
    for grd, padrao_xtb in MENSAGENS:
        pasta = (SRC / grd).parent
        partes = re.findall(r'<part file="([^"]+)"', original(grd).read_text(encoding="utf-8"))
        arquivos = [grd] + [(pasta / p).relative_to(SRC).as_posix() for p in partes]
        for rel in arquivos:  # parte sempre dos originais
            shutil.copy2(original(rel), SRC / rel)
        antigos = ids_das_mensagens(SRC / grd)
        for rel in arquivos:
            texto = (SRC / rel).read_text(encoding="utf-8")
            # Troca só o conteúdo de <message>, não nomes, comentários ou atributos.
            novo = re.sub(r"(<message\b[^>]*>)(.*?)(</message>)",
                          lambda m: m.group(1) + MARCA.sub(NOME, m.group(2)) + m.group(3),
                          texto, flags=re.S)
            novo = novo.replace(COPYRIGHT_ORIGINAL, COPYRIGHT_FYRO)
            novo = re.sub(r'(<message name="IDS_ABOUT_VERSION_COMPANY_NAME"[^>]*>\s*)The Chromium Authors', r"\1BigZ Studio", novo)
            if novo != texto:
                (SRC / rel).write_text(novo, encoding="utf-8")
        novos = ids_das_mensagens(SRC / grd)
        assert [n for n, _ in antigos] == [n for n, _ in novos]
        troca = {a: b for (_, a), (_, b) in zip(antigos, novos) if a != b}
        # O copyright não tem tradução: o texto "BigZ Studio." vale para todos os idiomas.
        sem_traducao = {b for (n, a), (_, b) in zip(antigos, novos) if n in ("IDS_ABOUT_VERSION_COPYRIGHT", "IDS_ABOUT_VERSION_COMPANY_NAME") and a != b}
        xtbs = sorted(SRC.glob(padrao_xtb))
        for xtb in xtbs:
            rel = xtb.relative_to(SRC).as_posix()
            t = original(rel).read_text(encoding="utf-8")
            t = re.sub(r'id="(\d+)"', lambda m: f'id="{troca.get(m.group(1), m.group(1))}"', t)
            t = re.sub(r"(<translation\b[^>]*>)(.*?)(</translation>)",
                       lambda m: m.group(1) + MARCA.sub(NOME, m.group(2)) + m.group(3), t, flags=re.S)
            for i in sem_traducao:
                t = re.sub(r'<translation id="%s">.*?</translation>\n?' % i, "", t, flags=re.S)
            if t != xtb.read_text(encoding="utf-8"):
                xtb.write_text(t, encoding="utf-8")
        total += len(troca); idiomas = max(idiomas, len(xtbs))
    return total, idiomas


def traducoes_extras():
    """Textos que o Chromium 159 deixa em inglês em pt-BR (novos, marcados como não
    traduzíveis ou mudados pela troca de domínios do ungoogled): tradução do Fyro."""
    import json
    extras = json.loads((BIZU / "traducoes_pt-BR.json").read_text(encoding="utf-8"))
    nomes = set(extras)
    feitas = 0
    for grd, padrao_xtb in MENSAGENS:
        pasta = (SRC / grd).parent
        partes = re.findall(r'<part file="([^"]+)"', original(grd).read_text(encoding="utf-8"))
        for rel in [grd] + [(pasta / q).relative_to(SRC).as_posix() for q in partes]:
            texto = (SRC / rel).read_text(encoding="utf-8")
            novo = re.sub(r'<message name="(\w+)"[^>]*>',
                          lambda m: re.sub(r'\s+translateable\s*=\s*"false"', "", m.group(0))
                          if m.group(1) in nomes else m.group(0), texto)
            if novo != texto:
                (SRC / rel).write_text(novo, encoding="utf-8")
        ids = {n: i for n, i in ids_das_mensagens(SRC / grd) if n in nomes}
        xtb = SRC / padrao_xtb.replace("*", "pt-BR")
        x = xtb.read_text(encoding="utf-8")
        tem = set(re.findall(r'<translation id="(\d+)"', x))
        novas = "".join(f'<translation id="{i}">{extras[n]}</translation>\n'
                        for n, i in ids.items() if i not in tem)
        if novas:
            x = x.replace("</translationbundle>", novas + "</translationbundle>")
            xtb.write_text(x, encoding="utf-8")
            feitas += novas.count("<translation ")
    return feitas


EXTENSOES = {  # pasta embutida -> (origem, o que não levar)
    "escudo": (BIZU.parent / "escudo", {"node_modules"}),
    "painel": (BIZU.parent / "extensao", set()),
}
RELEASE = "chrome/installer/mini_installer/chrome.release"


def copiar_extensoes(destino):
    """Copia as extensões para destino/extensoes; devolve os arquivos copiados."""
    alvo = Path(destino) / "extensoes"
    if alvo.exists():
        shutil.rmtree(alvo)
    for nome, (fonte, ignorar) in EXTENSOES.items():
        shutil.copytree(fonte, alvo / nome, ignore=lambda d, itens: [i for i in itens if i in ignorar])
    return sorted(p.relative_to(destino) for p in alvo.rglob("*") if p.is_file())


def main():
    # O ungoogled tira os .tlb prontos; o midl.py deixa um vazio no lugar e, na
    # compilação seguinte, tenta corrigir esse vazio e falha. Sem eles, o midl
    # gera de novo.
    for tlb in (SRC / "third_party/win_build_output/midl").rglob("*.tlb"):
        if tlb.stat().st_size == 0:
            tlb.unlink()
    # Arquivos que o Fyro mudava antes e não muda mais: voltam ao original.
    for rel in ("chrome/browser/extensions/extension_service.cc",
                "chrome/browser/extensions/standard_management_policy_provider.cc"):
        o = ORIGINAL / rel
        if o.exists() and o.read_bytes() != (SRC / rel).read_bytes():
            shutil.copy(o, SRC / rel)
    for rel, pares in TEXTOS.items():
        t = original(rel).read_text(encoding="utf-8")
        for a, b in pares:
            if a not in t:
                sys.exit(f"não achei em {rel}: {a}")
            t = t.replace(a, b)
        if rel.endswith("chromium_install_modes.h"):
            for campo, g in GUIDS.items():
                t, n = re.subn(r"(\.%s = )\{.*?\}\}," % campo, lambda m: m.group(1) + guid_c(g) + ",", t, flags=re.S)
                if n != 1:
                    sys.exit(f"não achei {campo}")
            t = t.replace("{7D2B3E1D-D096-4594-9D8F-A6667F12E0AC}", "{%s}" % ACTIVE_SETUP.upper())
        (SRC / rel).write_text(t, encoding="utf-8")
    # Extensões no instalador: copia para a pasta da compilação e lista no chrome.release.
    saida = SRC / "out" / "Default"
    if saida.exists():
        arquivos = copiar_extensoes(saida)
        pastas = sorted({a.parent for a in arquivos})
        linhas = ["", "# Fyro: extensoes embutidas, na pasta da versao."]
        # Na pasta da versão: o instalador só leva chrome.exe e essa pasta.
        linhas += [f"{p.as_posix().replace('/', chr(92))}\\*.*: %(VersionDir)s\\{p.as_posix().replace('/', chr(92))}\\" for p in pastas]
        # Escudo nativo: a DLL do motor e as listas, também na pasta da versão.
        sys.path.insert(0, str(BIZU))
        import escudo_nativo
        escudo_nativo.copiar_para(saida)
        linhas += ["", "# Fyro: escudo nativo (motor em Rust e listas).",
                   "fyro_escudo.dll: %(VersionDir)s\\",
                   "escudo-listas\\*.*: %(VersionDir)s\\escudo-listas\\"]
        t = original(RELEASE).read_text(encoding="utf-8")
        t = t.replace("[HIDPI]", "\n".join(linhas) + "\n\n[HIDPI]", 1)
        (SRC / RELEASE).write_text(t, encoding="utf-8")
    for rel, icone in ICONES_DESTINO.items():
        original(rel)
        shutil.copy2(ICONES / icone, SRC / rel)
    # O ninja não sabe que os .res dependem dos .ico: apaga para o rc rodar de novo.
    for res in ("chrome/app/chrome_dll_resources/chrome_dll.res", "chrome/chrome_initial/chrome_exe.res",
                "chrome/installer/mini_installer/lib/mini_installer.res", "chrome/installer/setup/setup/setup.res"):
        (SRC / "out/Default/obj" / res).unlink(missing_ok=True)
    sys.path.insert(0, str(BIZU))
    import visual
    visual.aplicar(SRC, original)
    import escudo_nativo
    escudo_nativo.aplicar(SRC, original)
    import modos
    modos.aplicar(SRC, original)
    mensagens, idiomas = marca_nas_mensagens()
    print(f"traduções do Fyro em pt-BR: {traducoes_extras()}")
    print(f"nome e pastas: {len(TEXTOS)} arquivos; ícones: {len(ICONES_DESTINO)}; "
          f"mensagens com o nome: {mensagens}, em {idiomas} idiomas")


if __name__ == "__main__":
    main()
