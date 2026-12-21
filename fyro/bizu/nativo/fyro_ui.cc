// Copyright 2026 BigZ Studio. Licença MPL-2.0.

#include "chrome/browser/ui/webui/fyro/fyro_ui.h"

#include <algorithm>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "base/command_line.h"
#include "base/files/file.h"
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/memory/ref_counted_memory.h"
#include "base/memory/weak_ptr.h"
#include "base/no_destructor.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_split.h"
#include "base/strings/string_util.h"
#include "base/system/sys_info.h"
#include "base/task/sequenced_task_runner.h"
#include "base/task/thread_pool.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "base/values.h"
#include "chrome/browser/browser_process.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/profiles/profile_manager.h"
#include "chrome/browser/resource_coordinator/lifecycle_unit_state.mojom.h"
#include "chrome/browser/resource_coordinator/tab_lifecycle_unit_external.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface_iterator.h"
#include "chrome/browser/ui/actions/chrome_action_id.h"
#include "chrome/browser/ui/tabs/tab_strip_model.h"
#include "chrome/browser/ui/toolbar/pinned_toolbar/pinned_toolbar_actions_model.h"
#include "chrome/browser/ui/webui/top_chrome/top_chrome_webui_config.h"
#include "chrome/common/chrome_paths.h"
#include "components/performance_manager/public/graph/graph.h"
#include "components/performance_manager/public/graph/page_node.h"
#include "components/performance_manager/public/graph/process_node.h"
#include "components/performance_manager/public/performance_manager.h"
#include "components/prefs/pref_service.h"
#include "components/prefs/scoped_user_pref_update.h"
#include "components/sessions/content/session_tab_helper.h"
#include "content/public/browser/download_manager.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/reload_type.h"
#include "content/public/browser/navigation_throttle.h"
#include "content/public/browser/navigation_throttle_registry.h"
#include "content/public/browser/url_data_source.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_ui.h"
#include "content/public/browser/web_ui_message_handler.h"
#include "content/public/browser/webui_config.h"
#include "content/public/browser/webui_config_map.h"
#include "content/public/common/referrer.h"
#include "ui/base/mojom/window_open_disposition.mojom.h"
#include "extensions/browser/api/web_request/fyro_escudo.h"
#include "net/base/url_util.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "services/network/public/mojom/content_security_policy.mojom.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/base_window.h"
#include "url/gurl.h"

namespace fyro {
namespace {

constexpr int kMB = 1024 * 1024;
constexpr char kListaDeGolpes[] =
    "https://raw.githubusercontent.com/marcaobigz/bizu-golpes-br/main/"
    "lista.txt";
constexpr char kGolpeDeTeste[] = "golpe-teste.invalid";  // sempre bloqueado

// ---- Preferências (registradas em theme_service.cc, veja bizu/modos.py) ----
constexpr char kDormirMin[] = "fyro.dormir_min";      // 0 = nunca
constexpr char kLimiteRam[] = "fyro.limite_ram_mb";   // 0 = sem limite
constexpr char kPcFraco[] = "fyro.pc_fraco";
constexpr char kPcFracoVisto[] = "fyro.pc_fraco_visto";
constexpr char kJogoAuto[] = "fyro.jogo_auto";
constexpr char kJogoCpu[] = "fyro.jogo_cpu";          // 0 = sem teto
constexpr char kAcordados[] = "fyro.acordados";
constexpr char kEconomia[] = "fyro.economia";
constexpr char kRelatorioJogo[] = "fyro.relatorio_jogo";

// Modo PC fraco (e o Gamer): abas dormem em 5 minutos e a RAM fica em 1,5 GB.
constexpr int kPcFracoDormir = 5;
constexpr int kPcFracoRam = 1536;
// Pelo limite de RAM, só dorme uma aba parada há pelo menos 2 minutos.
constexpr base::TimeDelta kCarencia = base::Minutes(2);

std::string SemWww(std::string_view entrada) {
  std::string host(entrada);
  host = base::ToLowerASCII(host);
  if (base::StartsWith(host, "www.")) {
    host = host.substr(4);
  }
  if (base::EndsWith(host, ".")) {
    host.pop_back();
  }
  return host;
}

// O site está numa lista? Vale para os subdomínios também.
bool NaLista(const std::set<std::string>& lista, std::string_view entrada) {
  std::string host(entrada);
  host = SemWww(host);
  while (!host.empty()) {
    if (lista.contains(host)) {
      return true;
    }
    const size_t ponto = host.find('.');
    if (ponto == std::string::npos) {
      return false;
    }
    host = host.substr(ponto + 1);
  }
  return false;
}

std::set<std::string> LerGolpes(const std::string& texto) {
  std::set<std::string> dominios = {kGolpeDeTeste};
  for (std::string_view linha : base::SplitStringPiece(
           texto, "\n", base::TRIM_WHITESPACE, base::SPLIT_WANT_NONEMPTY)) {
    // Uma regra por linha: ||dominio.com^
    if (base::StartsWith(linha, "||") && base::EndsWith(linha, "^") &&
        linha.size() > 4) {
      std::string d = base::ToLowerASCII(linha.substr(2, linha.size() - 3));
      if (d.find('.') != std::string::npos &&
          d.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789.-") ==
              std::string::npos) {
        dominios.insert(std::move(d));
      }
    }
  }
  return dominios;
}

int Mb(base::ByteSize b) {
  return static_cast<int>(b.InMiB());
}

// Memória de uma aba (estimativa do próprio Chromium), em MB. -1 se não sabe.
int MemoriaDaAba(content::WebContents* wc) {
  base::WeakPtr<performance_manager::PageNode> pagina =
      performance_manager::PerformanceManager::GetPrimaryPageNodeForWebContents(
          wc);
  return pagina ? Mb(pagina->EstimatePrivateFootprintSize()) : -1;
}

// Memória do navegador inteiro, em MB.
int MemoriaTotal() {
  performance_manager::Graph* grafo =
      performance_manager::PerformanceManager::GetGraph();
  if (!grafo) {
    return 0;
  }
  int64_t total = 0;
  for (const performance_manager::ProcessNode* p :
       grafo->GetAllProcessNodes()) {
    total += p->GetPrivateFootprint().InMiB();
  }
  return static_cast<int>(total);
}

// Uma aba de um perfil, com o que importa para decidir se ela dorme.
struct Aba {
  raw_ptr<content::WebContents> wc;
  raw_ptr<BrowserWindowInterface> janela;
  int indice;
  bool ativa;
};

std::vector<Aba> Abas(Profile* perfil) {
  std::vector<Aba> abas;
  ForEachCurrentBrowserWindowInterfaceOrderedByActivation(
      [&](BrowserWindowInterface* janela) {
        if (janela->GetProfile() != perfil) {
          return true;
        }
        TabStripModel* faixa = janela->GetTabStripModel();
        for (int i = 0; faixa && i < faixa->count(); ++i) {
          abas.push_back({faixa->GetWebContentsAt(i), janela, i,
                          i == faixa->active_index()});
        }
        return true;
      });
  return abas;
}

bool Dormindo(content::WebContents* wc) {
  auto* ciclo =
      resource_coordinator::TabLifecycleUnitExternal::FromWebContents(wc);
  return wc->WasDiscarded() ||
         (ciclo && ciclo->GetTabState() == ::mojom::LifecycleUnitState::DISCARDED);
}

bool Acordada(PrefService* prefs, content::WebContents* wc) {
  std::set<std::string> lista;
  for (const base::Value& v : prefs->GetList(kAcordados)) {
    if (v.is_string()) {
      lista.insert(v.GetString());
    }
  }
  return NaLista(lista, wc->GetLastCommittedURL().host());
}

// Pode dormir: não é a aba aberta nem uma página do navegador (chrome://), não toca som, não é de um site que nunca
// dorme e ainda não está dormindo.
bool PodeDormir(PrefService* prefs, const Aba& a) {
  return !a.ativa && !Dormindo(a.wc) && !a.wc->IsCurrentlyAudible() &&
         !a.wc->GetLastCommittedURL().SchemeIs("chrome") &&
         !Acordada(prefs, a.wc);
}

void Somar(PrefService* prefs, const char* nome, const char* chave,
           int64_t quanto) {
  ScopedDictPrefUpdate d(prefs, nome);
  const double atual = d->FindDouble(chave).value_or(0);
  d->Set(chave, atual + static_cast<double>(quanto));
}

bool Adormecer(Profile* perfil, content::WebContents* wc, int mb) {
  auto* ciclo =
      resource_coordinator::TabLifecycleUnitExternal::FromWebContents(wc);
  if (!ciclo ||
      !ciclo->DiscardTab(::mojom::LifecycleUnitDiscardReason::EXTERNAL,
                         mb > 0 ? static_cast<uint64_t>(mb) * 1024 : 0)) {
    return false;
  }
  PrefService* prefs = perfil->GetPrefs();
  Somar(prefs, kEconomia, "abas", 1);
  Somar(prefs, kEconomia, "ram_mb", std::max(mb, 0));
  return true;
}

const net::NetworkTrafficAnnotationTag kAnotacao =
    net::DefineNetworkTrafficAnnotation("fyro_golpes", R"(
      semantics {
        sender: "Fyro"
        description: "Baixa a lista pública de sites de golpe."
        trigger: "Ao abrir o navegador e uma vez por dia."
        data: "Nenhum dado da pessoa."
        destination: OTHER
      }
      policy { cookies_allowed: NO setting: "Sem opção." })");

// ---- Tarefas de fundo -------------------------------------------------------

class Servico {
 public:
  static Servico& Get() {
    static base::NoDestructor<Servico> servico;
    return *servico;
  }

  void Comecar() {
    if (relogio_.IsRunning()) {
      return;
    }
    relogio_.Start(FROM_HERE, base::Seconds(15),
                   base::BindRepeating(&Servico::Tique, base::Unretained(this)));
    CarregarGolpes();
  }

  // Abas paradas e limite de RAM, para um perfil.
  std::vector<int> ConferirAbas(Profile* perfil) {
    PrefService* prefs = perfil->GetPrefs();
    if (!prefs->FindPreference(kDormirMin)) {
      return {};
    }
    const bool apertado =
        prefs->GetBoolean(kPcFraco) || prefs->GetString("fyro.modo") == "gamer";
    int dormir = prefs->GetInteger(kDormirMin);
    int limite = prefs->GetInteger(kLimiteRam);
    if (apertado) {
      dormir = dormir > 0 ? std::min(dormir, kPcFracoDormir) : kPcFracoDormir;
      limite = limite > 0 ? std::min(limite, kPcFracoRam) : kPcFracoRam;
    }
    const base::Time agora = base::Time::Now();
    std::vector<Aba> candidatas;
    for (const Aba& a : Abas(perfil)) {
      if (PodeDormir(prefs, a)) {
        candidatas.push_back(a);
      }
    }
    std::vector<int> dormiram;
    std::set<content::WebContents*> escolhidas;
    // 1) Por tempo.
    if (dormir > 0) {
      for (const Aba& a : candidatas) {
        if (agora - a.wc->GetLastActiveTime() >= base::Minutes(dormir)) {
          escolhidas.insert(a.wc);
        }
      }
    }
    // 2) Pelo limite de RAM: as usadas há mais tempo, até caber.
    if (limite > 0) {
      int total = MemoriaTotal();
      for (const Aba& a : candidatas) {
        if (escolhidas.contains(a.wc)) {
          total -= std::max(MemoriaDaAba(a.wc), 0);
        }
      }
      std::vector<Aba> antigas;
      for (const Aba& a : candidatas) {
        if (!escolhidas.contains(a.wc) &&
            agora - a.wc->GetLastActiveTime() >= kCarencia) {
          antigas.push_back(a);
        }
      }
      std::sort(antigas.begin(), antigas.end(), [](const Aba& x, const Aba& y) {
        return x.wc->GetLastActiveTime() < y.wc->GetLastActiveTime();
      });
      for (const Aba& a : antigas) {
        if (total <= limite) {
          break;
        }
        escolhidas.insert(a.wc);
        total -= std::max(MemoriaDaAba(a.wc), 0);
      }
    }
    for (content::WebContents* wc : escolhidas) {
      const int id = sessions::SessionTabHelper::IdForTab(wc).id();
      if (Adormecer(perfil, wc, MemoriaDaAba(wc))) {
        dormiram.push_back(id);
      }
    }
    return dormiram;
  }

  // Põe para dormir a aba de fundo que mais gasta memória.
  bool AdormecerMaisPesada(Profile* perfil) {
    PrefService* prefs = perfil->GetPrefs();
    content::WebContents* pesada = nullptr;
    int mais = 0;
    for (const Aba& a : Abas(perfil)) {
      const int mb = MemoriaDaAba(a.wc);
      if (PodeDormir(prefs, a) && mb > mais) {
        pesada = a.wc;
        mais = mb;
      }
    }
    return pesada && Adormecer(perfil, pesada, mais);
  }

  bool golpe(std::string_view host) const {
    return NaLista(golpes_, host) && !NaLista(liberados_, host);
  }
  bool na_lista(std::string_view host) const {
    return NaLista(golpes_, host);
  }
  void Liberar(std::string_view host) { liberados_.insert(SemWww(host)); }
  size_t golpes() const { return golpes_.size(); }
  bool jogo_aberto() const { return jogo_aberto_; }
  bool em_jogo() const { return !inicio_do_jogo_.is_null(); }

 private:
  friend class base::NoDestructor<Servico>;
  Servico() = default;

  Profile* Principal() {
    ProfileManager* pm = g_browser_process->profile_manager();
    if (!pm) {
      return nullptr;
    }
    for (Profile* p : pm->GetLoadedProfiles()) {
      if (p->IsRegularProfile()) {
        return p;
      }
    }
    return nullptr;
  }

  void Tique() {
    Profile* perfil = Principal();
    if (!perfil || !perfil->GetPrefs()->FindPreference(kDormirMin)) {
      return;
    }
    PrefService* prefs = perfil->GetPrefs();
    // Na primeira vez, PC com até 4,5 GB de RAM já começa no Modo PC fraco.
    if (!prefs->GetBoolean(kPcFracoVisto)) {
      prefs->SetBoolean(kPcFracoVisto, true);
      const int64_t ram = base::SysInfo::AmountOfTotalPhysicalMemory().InMiB();
      prefs->SetBoolean(kPcFraco, ram > 0 && ram <= 4608);
    }
    // O botão do Fyro vai para a barra uma vez; depois a pessoa decide.
    if (!prefs->GetBoolean("fyro.painel_fixado")) {
      if (auto* barra = PinnedToolbarActionsModel::Get(perfil)) {
        barra->UpdatePinnedState(kActionSidePanelShowFeed, true);
        prefs->SetBoolean("fyro.painel_fixado", true);
      }
    }
    // Economia do escudo: soma o que foi bloqueado desde o último tique.
    const int64_t bloqueados = extensions::fyro_escudo::Bloqueados();
    const int64_t bytes = extensions::fyro_escudo::BytesPoupados();
    if (bloqueados > bloqueados_vistos_) {
      Somar(prefs, kEconomia, "bloqueados", bloqueados - bloqueados_vistos_);
      Somar(prefs, kEconomia, "bytes", bytes - bytes_vistos_);
    }
    bloqueados_vistos_ = bloqueados;
    bytes_vistos_ = bytes;
    if (!prefs->GetDict(kEconomia).FindDouble("desde")) {
      ScopedDictPrefUpdate(prefs, kEconomia)
          ->Set("desde", base::Time::Now().InSecondsFSinceUnixEpoch());
    }

    ConferirJogo(perfil);
    if (++tiques_ % 2 == 0) {  // a cada 30 segundos
      ConferirAbas(perfil);
    }
    if (base::Time::Now() - lista_baixada_ > base::Hours(24)) {
      BaixarGolpes();
    }
  }

  // Jogo aberto em tela cheia: o Fyro recua. Abas de fundo dormem, downloads
  // ficam em espera, a rede é limitada e as abas ganham um teto de CPU. Quando
  // o jogo fecha, os downloads voltam.
  void ConferirJogo(Profile* perfil) {
    PrefService* prefs = perfil->GetPrefs();
    jogo_aberto_ = extensions::fyro_escudo::JogoNaTela();
    const bool recuar = jogo_aberto_ && prefs->GetBoolean(kJogoAuto);
    extensions::fyro_escudo::Recuar(perfil, recuar,
                                    prefs->GetInteger(kJogoCpu));
    content::DownloadManager* downloads = perfil->GetDownloadManager();
    if (recuar && inicio_do_jogo_.is_null()) {
      inicio_do_jogo_ = base::Time::Now();
      int pausados = 0, dormiram = 0, liberado = 0;
      if (downloads) {
        content::DownloadManager::DownloadVector itens;
        downloads->GetAllDownloads(&itens);
        for (download::DownloadItem* d : itens) {
          if (d->GetState() == download::DownloadItem::IN_PROGRESS &&
              !d->IsPaused()) {
            d->Pause();
            pausados_.push_back(d->GetGuid());
            ++pausados;
          }
        }
      }
      for (const Aba& a : Abas(perfil)) {
        const int mb = MemoriaDaAba(a.wc);
        if (PodeDormir(prefs, a) && Adormecer(perfil, a.wc, mb)) {
          ++dormiram;
          liberado += std::max(mb, 0);
        }
      }
      Somar(prefs, kRelatorioJogo, "partidas", 1);
      Somar(prefs, kRelatorioJogo, "downloads", pausados);
      Somar(prefs, kRelatorioJogo, "abas", dormiram);
      Somar(prefs, kRelatorioJogo, "ram_mb", liberado);
    } else if (!recuar && !inicio_do_jogo_.is_null()) {
      if (downloads) {
        for (const std::string& guid : pausados_) {
          if (download::DownloadItem* d = downloads->GetDownloadByGuid(guid)) {
            d->Resume(/*user_resume=*/false);
          }
        }
      }
      pausados_.clear();
      Somar(prefs, kRelatorioJogo, "minutos",
            (base::Time::Now() - inicio_do_jogo_).InMinutes());
      inicio_do_jogo_ = base::Time();
    }
  }

  base::FilePath ArquivoDeGolpes() {
    base::FilePath pasta;
    base::PathService::Get(chrome::DIR_USER_DATA, &pasta);
    return pasta.AppendASCII("fyro-golpes.txt");
  }

  void CarregarGolpes() {
    golpes_ = {kGolpeDeTeste};
    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock(), base::TaskPriority::BEST_EFFORT},
        base::BindOnce(
            [](base::FilePath arquivo) {
              std::string texto;
              base::ReadFileToStringWithMaxSize(arquivo, &texto,
                                                5 * kMB);
              base::File::Info info;
              const bool velho =
                  !base::GetFileInfo(arquivo, &info) ||
                  base::Time::Now() - info.last_modified > base::Hours(24);
              return std::make_pair(LerGolpes(texto), velho);
            },
            ArquivoDeGolpes()),
        base::BindOnce(
            [](std::pair<std::set<std::string>, bool> r) {
              Servico& s = Get();
              s.golpes_ = std::move(r.first);
              s.lista_baixada_ = r.second ? base::Time() : base::Time::Now();
            }));
  }

  void BaixarGolpes() {
    if (baixando_ || !g_browser_process->shared_url_loader_factory()) {
      return;
    }
    baixando_ = true;
    lista_baixada_ = base::Time::Now();  // tenta de novo só amanhã
    auto pedido = std::make_unique<network::ResourceRequest>();
    const std::string teste =
        base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
            "fyro-golpes");  // só para os testes
    pedido->url = GURL(teste.empty() ? kListaDeGolpes : teste);
    pedido->credentials_mode = network::mojom::CredentialsMode::kOmit;
    auto loader =
        network::SimpleURLLoader::Create(std::move(pedido), kAnotacao);
    auto* bruto = loader.get();
    bruto->DownloadToString(
        g_browser_process->shared_url_loader_factory().get(),
        base::BindOnce(
            [](std::unique_ptr<network::SimpleURLLoader>, base::FilePath arquivo,
               std::optional<std::string> corpo) {
              Servico& s = Get();
              s.baixando_ = false;
              if (!corpo) {
                return;  // sem internet: a lista antiga continua valendo
              }
              s.golpes_ = LerGolpes(*corpo);
              base::ThreadPool::PostTask(
                  FROM_HERE, {base::MayBlock(), base::TaskPriority::BEST_EFFORT},
                  base::BindOnce(
                      [](base::FilePath arquivo, std::string texto) {
                        base::WriteFile(arquivo, texto);
                      },
                      arquivo, std::move(*corpo)));
            },
            std::move(loader), ArquivoDeGolpes()),
        5 * kMB);
  }

  base::RepeatingTimer relogio_;
  int tiques_ = 0;
  std::set<std::string> golpes_ = {kGolpeDeTeste};
  std::set<std::string> liberados_;  // "abrir mesmo assim", até fechar
  base::Time lista_baixada_;
  bool baixando_ = false;
  bool jogo_aberto_ = false;
  base::Time inicio_do_jogo_;
  std::vector<std::string> pausados_;
  int64_t bloqueados_vistos_ = 0;
  int64_t bytes_vistos_ = 0;
};

// ---- Barreira contra golpes ------------------------------------------------

class BarreiraDeGolpe : public content::NavigationThrottle {
 public:
  using content::NavigationThrottle::NavigationThrottle;

  ThrottleCheckResult WillStartRequest() override { return Conferir(); }
  ThrottleCheckResult WillRedirectRequest() override { return Conferir(); }
  const char* GetNameForLogging() override { return "FyroBarreiraDeGolpe"; }

 private:
  ThrottleCheckResult Conferir() {
    const GURL& url = navigation_handle()->GetURL();
    if (!url.SchemeIsHTTPOrHTTPS() || !Servico::Get().golpe(url.host())) {
      return PROCEED;
    }
    // Abre o aviso no lugar do site (depois que esta navegação for cancelada).
    content::WebContents* wc = navigation_handle()->GetWebContents();
    const GURL aviso = net::AppendQueryParameter(
        GURL(std::string("chrome://") + kHost + "/golpe"), "site",
        SemWww(url.host()));
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE, base::BindOnce(
                       [](base::WeakPtr<content::WebContents> wc, GURL aviso) {
                         if (wc) {
                           wc->GetController().LoadURL(
                               aviso, content::Referrer(),
                               ui::PAGE_TRANSITION_AUTO_TOPLEVEL,
                               std::string());
                         }
                       },
                       wc->GetWeakPtr(), aviso));
    return CANCEL_AND_IGNORE;
  }
};

// ---- Arquivos da página (pasta fyro-painel, ao lado do chrome.dll) ---------

class Arquivos : public content::URLDataSource {
 public:
  explicit Arquivos(std::string host) : host_(std::move(host)) {}

  std::string GetSource() override { return host_; }

  std::string GetMimeType(const GURL& url) override {
    const std::string caminho = Caminho(url);
    if (base::EndsWith(caminho, ".js")) return "text/javascript";
    if (base::EndsWith(caminho, ".css")) return "text/css";
    if (base::EndsWith(caminho, ".woff2")) return "font/woff2";
    if (base::EndsWith(caminho, ".png")) return "image/png";
    if (base::EndsWith(caminho, ".svg")) return "image/svg+xml";
    return "text/html";
  }

  bool ShouldServeMimeTypeAsContentTypeHeader() override { return true; }

  std::string GetContentSecurityPolicy(
      network::mojom::CSPDirectiveName diretiva) override {
    using D = network::mojom::CSPDirectiveName;
    switch (diretiva) {
      case D::ScriptSrc:
        return "script-src 'self';";
      case D::StyleSrc:
        return "style-src 'self' 'unsafe-inline';";
      case D::FontSrc:
        return "font-src 'self';";
      case D::ImgSrc:
        return "img-src 'self' data:;";
      case D::ConnectSrc:
        // Medir o ping e mandar a denúncia anônima.
        return "connect-src https://cloudflare.com "
               "https://bizu-denuncias.pressao-mundial-loggi.workers.dev;";
      case D::RequireTrustedTypesFor:
      case D::TrustedTypes:
        return std::string();
      default:
        return content::URLDataSource::GetContentSecurityPolicy(diretiva);
    }
  }

  void StartDataRequest(const GURL& url,
                        const content::WebContents::Getter& wc_getter,
                        GotDataCallback callback) override {
    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock(), base::TaskPriority::USER_BLOCKING},
        base::BindOnce(
            [](std::string caminho) -> scoped_refptr<base::RefCountedMemory> {
              base::FilePath pasta;
              if (caminho.empty() ||
                  !base::PathService::Get(base::DIR_MODULE, &pasta)) {
                return nullptr;
              }
              std::string texto;
              if (!base::ReadFileToStringWithMaxSize(
                      pasta.AppendASCII("fyro-painel").AppendASCII(caminho),
                      &texto, 2 * kMB)) {
                return nullptr;
              }
              return base::MakeRefCounted<base::RefCountedString>(
                  std::move(texto));
            },
            Caminho(url)),
        std::move(callback));
  }

 private:
  // Só nomes simples de arquivos da pasta (nada de ".."). Vazio se não vale.
  static std::string Caminho(const GURL& url) {
    std::string c(url.path());
    if (!c.empty() && c[0] == '/') {
      c = c.substr(1);
    }
    if (c.empty()) {
      c = "painel.html";
    } else if (c == "golpe") {
      c = "golpe.html";
    }
    if (c.find("..") != std::string::npos ||
        c.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_./") !=
            std::string::npos) {
      return std::string();
    }
    return c;
  }

  const std::string host_;
};

// ---- Conversa com a página (chrome.send) -----------------------------------

class Conversa : public content::WebUIMessageHandler {
 public:
  void RegisterMessages() override {
    Registrar("estado", &Conversa::Estado);
    Registrar("preferencias", &Conversa::Preferencias);
    Registrar("modo", &Conversa::Modo);
    Registrar("pesada", &Conversa::Pesada);
    Registrar("conferir", &Conversa::Conferir);
    Registrar("zerarEconomia", &Conversa::ZerarEconomia);
    Registrar("abrirAba", &Conversa::AbrirAba);
    Registrar("abaAtual", &Conversa::AbaAtual);
    Registrar("liberarGolpe", &Conversa::LiberarGolpe);
    Registrar("abrir", &Conversa::Abrir);
    Registrar("escudo", &Conversa::Escudo);
    Registrar("alternarEscudo", &Conversa::AlternarEscudo);
  }

 private:
  using Metodo = base::Value (Conversa::*)(const base::ListValue&);

  void Registrar(const char* nome, Metodo metodo) {
    web_ui()->RegisterMessageCallback(
        nome, base::BindRepeating(&Conversa::Responder, base::Unretained(this),
                                  metodo));
  }

  // Toda mensagem chega como [id da resposta, argumentos...].
  void Responder(Metodo metodo, const base::ListValue& args) {
    AllowJavascript();
    if (args.empty()) {
      return;
    }
    base::ListValue resto;
    for (size_t i = 1; i < args.size(); ++i) {
      resto.Append(args[i].Clone());
    }
    ResolveJavascriptCallback(args[0], (this->*metodo)(resto));
  }

  Profile* perfil() { return Profile::FromWebUI(web_ui()); }
  PrefService* prefs() { return perfil()->GetPrefs(); }

  base::Value Estado(const base::ListValue&) {
    // O painel lateral só aparece depois que a página avisa que está pronta.
    auto* lateral = web_ui()->GetController()->GetAs<FyroPainelUI>();
    if (lateral && !mostrado_ && lateral->embedder()) {
      mostrado_ = true;
      lateral->embedder()->ShowUI();
    }
    PrefService* p = prefs();
    base::DictValue d;
    d.Set("modo", p->GetString("fyro.modo"));
    d.Set("rede", p->GetInteger("fyro.rede_mbps"));
    base::DictValue c;
    c.Set("dormir", p->GetInteger(kDormirMin));
    c.Set("limite", p->GetInteger(kLimiteRam));
    c.Set("pcFraco", p->GetBoolean(kPcFraco));
    c.Set("jogoAuto", p->GetBoolean(kJogoAuto));
    c.Set("cpu", p->GetInteger(kJogoCpu));
    c.Set("acordados", p->GetList(kAcordados).Clone());
    d.Set("config", std::move(c));
    d.Set("versaoNova", extensions::fyro_escudo::VersaoNova());
    d.Set("jogoAberto", Servico::Get().jogo_aberto());
    d.Set("emJogo", Servico::Get().em_jogo());
    d.Set("relatorio", p->GetDict(kRelatorioJogo).Clone());
    d.Set("economia", p->GetDict(kEconomia).Clone());
    d.Set("totalMb", MemoriaTotal());
    d.Set("golpes", static_cast<int>(Servico::Get().golpes()));
    base::ListValue abas;
    for (const Aba& a : Abas(perfil())) {
      base::DictValue aba;
      aba.Set("id", sessions::SessionTabHelper::IdForTab(a.wc).id());
      aba.Set("titulo", a.wc->GetTitle());
      aba.Set("ativa", a.ativa);
      aba.Set("dormindo", Dormindo(a.wc));
      aba.Set("mb", MemoriaDaAba(a.wc));
      abas.Append(std::move(aba));
    }
    d.Set("abas", std::move(abas));
    return base::Value(std::move(d));
  }

  // { dormir, limite, pcFraco, jogoAuto, cpu, acordados: "a.com, b.com" }
  base::Value Preferencias(const base::ListValue& args) {
    const base::DictValue* c =
        !args.empty() && args[0].is_dict() ? &args[0].GetDict() : nullptr;
    if (c) {
      PrefService* p = prefs();
      auto escolha = [&](const char* chave, const char* pref,
                         std::initializer_list<int> validos) {
        std::optional<int> v = c->FindInt(chave);
        if (v && (*v == 0 || std::ranges::find(validos, *v) != validos.end())) {
          p->SetInteger(pref, *v);
        }
      };
      escolha("dormir", kDormirMin, {5, 15, 30, 60});
      escolha("limite", kLimiteRam, {1024, 1536, 2048, 3072, 4096});
      escolha("cpu", kJogoCpu, {10, 25, 50});
      if (std::optional<bool> v = c->FindBool("pcFraco")) {
        p->SetBoolean(kPcFraco, *v);
      }
      if (std::optional<bool> v = c->FindBool("jogoAuto")) {
        p->SetBoolean(kJogoAuto, *v);
      }
      if (const std::string* texto = c->FindString("acordados")) {
        base::ListValue lista;
        for (std::string_view d : base::SplitStringPiece(
                 *texto, ", ;\n", base::TRIM_WHITESPACE,
                 base::SPLIT_WANT_NONEMPTY)) {
          std::string dominio = SemWww(std::string(d));
          if (base::StartsWith(dominio, "http://") ||
              base::StartsWith(dominio, "https://")) {
            dominio = SemWww(GURL(dominio).host());
          }
          if (dominio.find('.') != std::string::npos &&
              dominio.find_first_not_of(
                  "abcdefghijklmnopqrstuvwxyz0123456789.-") ==
                  std::string::npos &&
              lista.size() < 50) {
            lista.Append(dominio);
          }
        }
        p->SetList(kAcordados, std::move(lista));
      }
    }
    return Estado(args);
  }

  // [nome ou "", rede ou -1]
  base::Value Modo(const base::ListValue& args) {
    PrefService* p = prefs();
    if (!args.empty() && args[0].is_string()) {
      const std::string& nome = args[0].GetString();
      if (nome == "default" || nome == "gamer" || nome == "clean" ||
          nome == "work") {
        p->SetString("fyro.modo", nome);
      }
    }
    if (args.size() > 1 && args[1].is_int() && args[1].GetInt() >= 0 &&
        args[1].GetInt() <= 1000) {
      p->SetInteger("fyro.rede_mbps", args[1].GetInt());
    }
    extensions::fyro_escudo::AplicarRedeDoModo(perfil());
    base::DictValue d;
    d.Set("modo", p->GetString("fyro.modo"));
    d.Set("rede", p->GetInteger("fyro.rede_mbps"));
    return base::Value(std::move(d));
  }

  base::Value Pesada(const base::ListValue&) {
    return base::Value(Servico::Get().AdormecerMaisPesada(perfil()));
  }

  base::Value Conferir(const base::ListValue&) {
    base::ListValue ids;
    for (int id : Servico::Get().ConferirAbas(perfil())) {
      ids.Append(id);
    }
    return base::Value(std::move(ids));
  }

  base::Value ZerarEconomia(const base::ListValue&) {
    base::DictValue d;
    d.Set("desde", base::Time::Now().InSecondsFSinceUnixEpoch());
    prefs()->SetDict(kEconomia, std::move(d));
    prefs()->SetDict(kRelatorioJogo, base::DictValue());
    return base::Value(true);
  }

  base::Value AbrirAba(const base::ListValue& args) {
    if (args.empty() || !args[0].is_int()) {
      return base::Value(false);
    }
    for (const Aba& a : Abas(perfil())) {
      if (sessions::SessionTabHelper::IdForTab(a.wc).id() == args[0].GetInt()) {
        a.janela->GetTabStripModel()->ActivateTabAt(a.indice);
        if (ui::BaseWindow* w = a.janela->GetWindow()) {
          w->Activate();
        }
        return base::Value(true);
      }
    }
    return base::Value(false);
  }

  // O site da aba aberta, para a denúncia: só o domínio, nunca o link.
  base::Value AbaAtual(const base::ListValue&) {
    for (const Aba& a : Abas(perfil())) {
      if (a.ativa) {
        const GURL& url = a.wc->GetLastCommittedURL();
        if (url.SchemeIsHTTPOrHTTPS() &&
            url.host().find('.') != std::string::npos) {
          return base::Value(SemWww(std::string(url.host())));
        }
        return base::Value(std::string());  // primeira janela: só a da frente
      }
    }
    return base::Value(std::string());
  }

  // O escudo na aba aberta: o site, se está desligado e quantos bloqueou.
  base::Value Escudo(const base::ListValue&) {
    base::DictValue d;
    d.Set("pronto", extensions::fyro_escudo::Pronto());
    for (const Aba& a : Abas(perfil())) {
      if (!a.ativa) {
        continue;
      }
      const GURL& url = a.wc->GetLastCommittedURL();
      if (url.SchemeIsHTTPOrHTTPS()) {
        const std::string site = SemWww(url.host());
        d.Set("site", site);
        d.Set("desligado", extensions::fyro_escudo::SitePausado(site));
        d.Set("bloqueados", extensions::fyro_escudo::BloqueadosNaAba(
                                sessions::SessionTabHelper::IdForTab(a.wc).id()));
      }
      break;
    }
    return base::Value(std::move(d));
  }

  // Liga ou desliga o escudo no site da aba aberta e recarrega a página.
  base::Value AlternarEscudo(const base::ListValue& args) {
    for (const Aba& a : Abas(perfil())) {
      if (!a.ativa) {
        continue;
      }
      const GURL& url = a.wc->GetLastCommittedURL();
      if (url.SchemeIsHTTPOrHTTPS()) {
        extensions::fyro_escudo::AlternarPausa(SemWww(url.host()));
        a.wc->GetController().Reload(content::ReloadType::NORMAL, false);
      }
      break;
    }
    return Escudo(args);
  }

  // "Abrir mesmo assim", só da tela de aviso e só para um site da lista.
  base::Value LiberarGolpe(const base::ListValue& args) {
    if (args.empty() || !args[0].is_string() ||
        web_ui()->GetWebContents()->GetLastCommittedURL().host() != kHost ||
        web_ui()->GetWebContents()->GetLastCommittedURL().path() != "/golpe" ||
        !Servico::Get().na_lista(args[0].GetString())) {
      return base::Value(false);
    }
    Servico::Get().Liberar(args[0].GetString());
    return base::Value(true);
  }

  // Abre um endereço numa aba nova (links do painel lateral).
  base::Value Abrir(const base::ListValue& args) {
    if (args.empty() || !args[0].is_string()) {
      return base::Value(false);
    }
    const GURL url(args[0].GetString());
    if (!url.SchemeIs("https")) {
      return base::Value(false);
    }
    bool aberto = false;
    ForEachCurrentBrowserWindowInterfaceOrderedByActivation(
        [&](BrowserWindowInterface* janela) {
          if (janela->GetProfile() != perfil()) {
            return true;
          }
          janela->OpenGURL(
              url, ui::mojom::WindowOpenDisposition::kNewForegroundTab);
          aberto = true;
          return false;
        });
    return base::Value(aberto);
  }

  bool mostrado_ = false;
};

void Montar(content::WebUI* web_ui, const char* host) {
  content::URLDataSource::Add(Profile::FromWebUI(web_ui),
                              std::make_unique<Arquivos>(host));
  web_ui->AddMessageHandler(std::make_unique<Conversa>());
}

class FyroUIConfig : public content::DefaultWebUIConfig<FyroUI> {
 public:
  FyroUIConfig() : DefaultWebUIConfig("chrome", kHost) {}
};

class FyroPainelUIConfig : public DefaultTopChromeWebUIConfig<FyroPainelUI> {
 public:
  FyroPainelUIConfig() : DefaultTopChromeWebUIConfig("chrome", kHostLateral) {}
  bool IsPreloadable() override { return false; }
};

}  // namespace

FyroUI::FyroUI(content::WebUI* web_ui) : content::WebUIController(web_ui) {
  Montar(web_ui, kHost);
}
FyroUI::~FyroUI() = default;
WEB_UI_CONTROLLER_TYPE_IMPL(FyroUI)

FyroPainelUI::FyroPainelUI(content::WebUI* web_ui)
    : TopChromeWebUIController(web_ui, /*enable_chrome_send=*/true) {
  Montar(web_ui, kHostLateral);
}
FyroPainelUI::~FyroPainelUI() = default;
WEB_UI_CONTROLLER_TYPE_IMPL(FyroPainelUI)

void RegistrarPaginas(content::WebUIConfigMap& map) {
  map.AddWebUIConfig(std::make_unique<FyroUIConfig>());
  map.AddWebUIConfig(std::make_unique<FyroPainelUIConfig>());
  // As tarefas de fundo começam com o navegador já aberto.
  base::SequencedTaskRunner::GetCurrentDefault()->PostDelayedTask(
      FROM_HERE, base::BindOnce([] { Servico::Get().Comecar(); }),
      base::Seconds(10));
}

void TalvezBarrarGolpe(content::NavigationThrottleRegistry& registry) {
  content::NavigationHandle& n = registry.GetNavigationHandle();
  if (n.IsInPrimaryMainFrame() && !n.IsSameDocument()) {
    registry.AddThrottle(std::make_unique<BarreiraDeGolpe>(registry));
  }
}

}  // namespace fyro
