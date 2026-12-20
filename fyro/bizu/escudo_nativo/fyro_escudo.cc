// Copyright 2026 BigZ Studio. Licença MPL-2.0.

#include "extensions/browser/api/web_request/fyro_escudo.h"

#include <map>
#include <optional>
#include <set>
#include <string>
#include <iterator>
#include <memory>
#include <vector>

#include "base/base64.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/json/json_reader.h"
#include "base/process/launch.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "base/version.h"
#include "components/version_info/version_info.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/json/json_writer.h"
#include "base/native_library.h"
#include "base/no_destructor.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/unguessable_token.h"
#include "base/task/sequenced_task_runner.h"
#include "base/task/thread_pool.h"
#include "base/values.h"
#include "base/process/process.h"
#include "base/process/process_handle.h"
#include "build/build_config.h"
#include "components/prefs/pref_service.h"
#include "components/user_prefs/user_prefs.h"
#include "content/public/browser/browser_child_process_host_iterator.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/storage_partition.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "extensions/browser/api/web_request/web_request_info.h"
#include "extensions/common/api/web_request/web_request_resource_type.h"
#include "net/base/net_errors.h"
#include "net/base/url_util.h"
#include "url/gurl.h"
#include "url/origin.h"

#if BUILDFLAG(IS_WIN)
#include <windows.h>

#include <shellapi.h>
#endif

namespace extensions::fyro_escudo {
namespace {

constexpr char kEndereco[] = "fyro-escudo.invalid";
constexpr int kVersaoDaDll = 2;
enum Resposta { kPassa = 0, kBloqueia = 1, kRedireciona = 2 };

// As funções da DLL (veja escudo-rust/src/lib.rs).
struct Motor {
  using Verificar = int32_t (*)(const void*, const char*, const char*,
                                const char*, char**);
  using Texto = char* (*)(const void*, const char*);
  using Soltar = void (*)(char*);

  const void* motor = nullptr;
  Verificar verificar = nullptr;
  Texto cosmetico = nullptr;
  Texto por_classes = nullptr;
  Soltar soltar = nullptr;
  void (*liberar)(void*) = nullptr;

  std::string Chamar(Texto f, const std::string& entrada) const {
    char* saida = f(motor, entrada.c_str());
    if (!saida) {
      return std::string();
    }
    std::string texto(saida);
    soltar(saida);
    return texto;
  }
};

// Carrega a DLL e monta o motor com as listas ao lado dela. Roda fora da linha
// da interface; leva uns 100 ms. A DLL fica carregada até o navegador fechar.
// Listas que o Fyro atualiza sozinho, uma vez por dia (veja AtualizarListas).
// Os nomes são os mesmos da pasta escudo-listas que vem com o navegador.
struct Lista {
  const char* nome;
  const char* url;
};
constexpr Lista kListas[] = {
    {"easylist.txt", "https://easylist.to/easylist/easylist.txt"},
    {"easyprivacy.txt", "https://easylist.to/easylist/easyprivacy.txt"},
    {"cookies.txt", "https://secure.fanboy.co.nz/fanboy-cookiemonster.txt"},
    {"ubo-filtros.txt",
     "https://ublockorigin.github.io/uAssets/filters/filters.txt"},
    {"ubo-privacidade.txt",
     "https://ublockorigin.github.io/uAssets/filters/privacy.txt"},
    {"ubo-desquebrar.txt",
     "https://ublockorigin.github.io/uAssets/filters/unbreak.txt"},
    {"ubo-correcoes.txt",
     "https://ublockorigin.github.io/uAssets/filters/quick-fixes.txt"},
    {"peter-lowe.txt",
     "https://pgl.yoyo.org/adservers/serverlist.php?hostformat=adblockplus&"
     "showintro=0&mimetype=plaintext"},
};

std::optional<Motor> Carregar(const base::FilePath& listas_do_usuario) {
  base::FilePath pasta;
  if (!base::PathService::Get(base::DIR_MODULE, &pasta)) {
    return std::nullopt;
  }
  base::NativeLibrary dll = base::LoadNativeLibrary(
      pasta.Append(FILE_PATH_LITERAL("fyro_escudo.dll")), nullptr);
  if (!dll) {
    return std::nullopt;
  }
  auto pegar = [dll](const char* nome) {
    return base::GetFunctionPointerFromNativeLibrary(dll, nome);
  };
  auto versao = reinterpret_cast<uint32_t (*)()>(pegar("fyro_versao"));
  auto das_listas = reinterpret_cast<void* (*)(const uint8_t*, size_t,
                                               const uint8_t*, size_t)>(
      pegar("fyro_motor_das_listas"));
  auto recursos = reinterpret_cast<bool (*)(void*, const uint8_t*, size_t)>(
      pegar("fyro_recursos"));
  Motor m;
  m.verificar = reinterpret_cast<Motor::Verificar>(pegar("fyro_verificar"));
  m.cosmetico = reinterpret_cast<Motor::Texto>(pegar("fyro_cosmetico"));
  m.por_classes = reinterpret_cast<Motor::Texto>(pegar("fyro_por_classes"));
  m.soltar = reinterpret_cast<Motor::Soltar>(pegar("fyro_soltar_texto"));
  m.liberar = reinterpret_cast<void (*)(void*)>(pegar("fyro_motor_soltar"));
  if (!versao || versao() != kVersaoDaDll || !das_listas || !recursos ||
      !m.verificar || !m.cosmetico || !m.por_classes || !m.soltar) {
    return std::nullopt;
  }

  const base::FilePath listas_dir =
      pasta.Append(FILE_PATH_LITERAL("escudo-listas"));
  // As listas do uBO ("ubo-*.txt") são confiáveis: podem usar os scriptlets
  // mais poderosos. As outras, não.
  std::string listas, confiaveis;
  base::FileEnumerator arquivos(listas_dir, false, base::FileEnumerator::FILES,
                                FILE_PATH_LITERAL("*.txt"));
  for (base::FilePath p = arquivos.Next(); !p.empty(); p = arquivos.Next()) {
    std::string texto;
    // A cópia baixada hoje (na pasta do usuário) vale mais que a de fábrica.
    const base::FilePath nova = listas_do_usuario.Append(p.BaseName());
    if (!listas_do_usuario.empty() && base::ReadFileToString(nova, &texto)) {
    } else {
      texto.clear();
      base::ReadFileToString(p, &texto);
    }
    if (!texto.empty()) {
      std::string& alvo =
          base::StartsWith(p.BaseName().AsUTF8Unsafe(), "ubo-") ? confiaveis
                                                                 : listas;
      alvo += texto;
      alvo += '\n';
    }
  }
  if (listas.empty() && confiaveis.empty()) {
    return std::nullopt;
  }
  void* motor = das_listas(
      reinterpret_cast<const uint8_t*>(listas.data()), listas.size(),
      reinterpret_cast<const uint8_t*>(confiaveis.data()), confiaveis.size());
  if (!motor) {
    return std::nullopt;
  }
  std::string json;
  if (base::ReadFileToString(
          listas_dir.Append(FILE_PATH_LITERAL("recursos.json")), &json)) {
    recursos(motor, reinterpret_cast<const uint8_t*>(json.data()), json.size());
  }
  m.motor = motor;
  return m;
}

// Tudo aqui é usado só na linha da interface, onde o webRequest roda.
struct Estado {
  enum Fase { kNada, kCarregando, kPronto, kFalhou } fase = kNada;
  Motor motor;
  std::set<std::string> pausados;          // sites em que a pessoa desligou
  std::map<int, std::string> site_da_aba;  // aba -> site da página principal
  base::FilePath listas_do_usuario;  // User Data/escudo-listas
  scoped_refptr<network::SharedURLLoaderFactory> rede;
  base::RepeatingTimer relogio;      // listas e versão nova, a cada 6 horas
  std::string versao_nova;           // baixada e instalada; falta reiniciar
};

Estado& Est() {
  static base::NoDestructor<Estado> estado;
  return *estado;
}

void Iniciar() {
  Estado& e = Est();
  if (e.fase != Estado::kNada) {
    return;
  }
  e.fase = Estado::kCarregando;
  base::ThreadPool::PostTaskAndReplyWithResult(
      FROM_HERE,
      {base::MayBlock(), base::TaskPriority::USER_BLOCKING,
       base::TaskShutdownBehavior::CONTINUE_ON_SHUTDOWN},
      base::BindOnce(&Carregar, e.listas_do_usuario),
      base::BindOnce([](std::optional<Motor> m) {
        Estado& e = Est();
        if (m) {
          e.motor = *m;
          e.fase = Estado::kPronto;
        } else {
          e.fase = Estado::kFalhou;
        }
      }));
}

// "www.exemplo.com.br" -> "exemplo.com.br". Vazio fora de http e https.
std::string Site(const GURL& url) {
  if (!url.SchemeIsHTTPOrHTTPS()) {
    return std::string();
  }
  std::string host = base::ToLowerASCII(url.host());
  if (base::StartsWith(host, "www.")) {
    host = host.substr(4);
  }
  return host;
}

std::string SiteDoPedido(const WebRequestInfo& r) {
  Estado& e = Est();
  auto aba = e.site_da_aba.find(r.frame_data.tab_id);
  if (r.frame_data.tab_id >= 0 && aba != e.site_da_aba.end()) {
    return aba->second;
  }
  return r.initiator ? Site(r.initiator->GetURL()) : std::string();
}

bool Pausado(const std::string& site) {
  return !site.empty() && Est().pausados.contains(site);
}

GURL ComoDados(const std::string& json) {
  return GURL("data:application/json;base64," + base::Base64Encode(json));
}

std::string Json(base::DictValue d) {
  return base::WriteJson(d).value_or("{}");
}

// Limite de rede do modo Gamer. O serviço de rede do Fyro põe todo pedido sem
// DevTools nesse perfil de limite (veja modos.py), então as condições valem
// para o navegador inteiro, somadas entre as abas.
const base::UnguessableToken& PerfilDeRede() {
  static const base::UnguessableToken t =
      base::UnguessableToken::Deserialize(0x46595230524544ULL, 0x47414D4552ULL)
          .value();
  return t;
}

// Um jogo (ou outro programa) em tela cheia, que não seja o próprio Fyro.
bool JogoAberto() {
#if BUILDFLAG(IS_WIN)
  QUERY_USER_NOTIFICATION_STATE estado;
  if (FAILED(SHQueryUserNotificationState(&estado)) ||
      (estado != QUNS_BUSY && estado != QUNS_RUNNING_D3D_FULL_SCREEN)) {
    return false;
  }
  DWORD processo = 0;
  GetWindowThreadProcessId(GetForegroundWindow(), &processo);
  return processo != 0 && processo != base::GetCurrentProcId();
#else
  return false;
#endif
}

// A extensão avisa quando a pessoa quer que o Fyro recue ao abrir um jogo.
bool g_jogo_ativo = false;

#if BUILDFLAG(IS_WIN)
// Um "job" do Windows por aba, cada um com um teto de CPU. O processo da aba já
// está no job do sandbox; o nosso entra aninhado dentro dele.
std::map<base::ProcessId, HANDLE>& JobsDeCpu() {
  static base::NoDestructor<std::map<base::ProcessId, HANDLE>> jobs;
  return *jobs;
}

void LimitarCpu(const base::Process& processo, int porcento) {
  auto& jobs = JobsDeCpu();
  auto it = jobs.find(processo.Pid());
  if (it == jobs.end()) {
    if (porcento <= 0) {
      return;
    }
    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (!job) {
      return;
    }
    if (!AssignProcessToJobObject(job, processo.Handle())) {
      CloseHandle(job);
      return;
    }
    it = jobs.emplace(processo.Pid(), job).first;
  }
  JOBOBJECT_CPU_RATE_CONTROL_INFORMATION info = {};
  if (porcento > 0) {
    info.ControlFlags =
        JOB_OBJECT_CPU_RATE_CONTROL_ENABLE | JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP;
    info.CpuRate = porcento * 100;  // em centésimos de por cento
  }
  SetInformationJobObject(it->second, JobObjectCpuRateControlInformation,
                          &info, sizeof(info));
}

void Prioridade(const base::Process& processo, bool baixa) {
  if (processo.IsValid()) {
    SetPriorityClass(processo.Handle(), baixa ? BELOW_NORMAL_PRIORITY_CLASS
                                              : NORMAL_PRIORITY_CLASS);
  }
}
#endif

// Durante o jogo: todos os processos do Fyro com prioridade abaixo do normal
// no Windows, e cada aba com um teto de CPU (0 = sem teto). Fora do jogo, volta
// tudo ao normal. Repetido a cada consulta, para pegar abas novas.
void RecuarCpu(bool jogo, int porcento) {
#if BUILDFLAG(IS_WIN)
  Prioridade(base::Process::Current(), jogo);
  for (auto it = content::RenderProcessHost::AllHostsIterator(); !it.IsAtEnd();
       it.Advance()) {
    content::RenderProcessHost* host = it.GetCurrentValue();
    if (!host || !host->GetProcess().IsValid()) {
      continue;
    }
    const base::Process& processo = host->GetProcess();
    if (!processo.IsValid()) {
      continue;
    }
    Prioridade(processo, jogo);
    LimitarCpu(processo, jogo ? porcento : 0);
  }
  for (content::BrowserChildProcessHostIterator it; !it.Done(); ++it) {
    Prioridade(it.GetProcess(), jogo);
  }
  if (!jogo) {  // os processos que já fecharam não precisam mais do job
    for (auto& [pid, job] : JobsDeCpu()) {
      CloseHandle(job);
    }
    JobsDeCpu().clear();
  }
#endif
}

void AplicarRede(content::BrowserContext* contexto, PrefService* prefs) {
  const int mbps = prefs->GetString("fyro.modo") == "gamer" || g_jogo_ativo
                       ? prefs->GetInteger("fyro.rede_mbps")
                       : 0;
  std::vector<network::mojom::MatchedNetworkConditionsPtr> condicoes;
  if (mbps > 0) {
    auto c = network::mojom::NetworkConditions::New();
    c->download_throughput = mbps * 1000.0 * 1000.0 / 8.0;  // bytes por segundo
    c->upload_throughput = c->download_throughput;
    condicoes.push_back(network::mojom::MatchedNetworkConditions::New(
        std::string(), std::move(c)));
  }
  static const base::UnguessableToken cliente =
      base::UnguessableToken::Create();
  contexto->GetDefaultStoragePartition()->GetNetworkContext()
      ->SetNetworkConditions(PerfilDeRede(), cliente, std::move(condicoes));
}

// Perguntas ao endereço fyro-escudo.invalid. Nada sai do computador: a
// resposta volta aqui mesmo, num endereço data:.
int Responder(content::BrowserContext* contexto, const WebRequestInfo& r,
              GURL* new_url) {
  Estado& e = Est();
  const bool pronto = e.fase == Estado::kPronto;
  const std::string caminho(r.url.path());
  std::string valor;

  // O que esconder e o que rodar numa página. Pedido da própria página.
  if (caminho == "/pagina" &&
      net::GetValueForKeyInQuery(r.url, "url", &valor)) {
    const GURL pagina(valor);
    std::string resposta = "{}";
    if (pronto && !Pausado(SiteDoPedido(r)) && pagina.SchemeIsHTTPOrHTTPS()) {
      resposta = e.motor.Chamar(e.motor.cosmetico, pagina.spec());
    }
    *new_url = ComoDados(resposta.empty() ? "{}" : resposta);
    return net::OK;
  }

  // Seletores genéricos para as classes e ids que a página tem.
  if (caminho == "/classes" && net::GetValueForKeyInQuery(r.url, "d", &valor)) {
    std::string resposta = "[]";
    if (pronto && !Pausado(SiteDoPedido(r))) {
      resposta = e.motor.Chamar(e.motor.por_classes, valor);
    }
    *new_url = ComoDados(resposta.empty() ? "[]" : resposta);
    return net::OK;
  }

  // Ligar, desligar e consultar: só a extensão do escudo pergunta isso.
  const bool da_extensao =
      r.initiator && r.initiator->scheme() == "chrome-extension";
  if (da_extensao && (caminho == "/pausa" || caminho == "/estado") &&
      net::GetValueForKeyInQuery(r.url, "site", &valor)) {
    const std::string site = base::ToLowerASCII(valor);
    if (caminho == "/pausa" && !site.empty() && !e.pausados.erase(site)) {
      e.pausados.insert(site);
    }
    base::DictValue d;
    d.Set("pausado", Pausado(site));
    d.Set("pronto", pronto);
    d.Set("falhou", e.fase == Estado::kFalhou);
    d.Set("versao_nova", e.versao_nova);
    *new_url = ComoDados(Json(std::move(d)));
    return net::OK;
  }

  PrefService* prefs =
      contexto ? user_prefs::UserPrefs::Get(contexto) : nullptr;

  // Jogo aberto? Com recuar=1, o limite de rede vale enquanto o jogo estiver
  // aberto, mesmo fora do modo Gamer.
  if (da_extensao && caminho == "/jogo" && prefs &&
      prefs->FindPreference("fyro.rede_mbps")) {
    // simular=1 só serve aos testes automáticos, que rodam sem tela.
    const bool jogo = JogoAberto() ||
                      (net::GetValueForKeyInQuery(r.url, "simular", &valor) &&
                       valor == "1");
    const bool recuar =
        net::GetValueForKeyInQuery(r.url, "recuar", &valor) && valor == "1";
    int cpu = 0;
    if (!net::GetValueForKeyInQuery(r.url, "cpu", &valor) ||
        !base::StringToInt(valor, &cpu) || cpu < 0 || cpu > 100) {
      cpu = 0;
    }
    const bool antes = g_jogo_ativo;
    g_jogo_ativo = jogo && recuar;
    if (antes != g_jogo_ativo) {
      AplicarRede(contexto, prefs);
    }
    if (antes || g_jogo_ativo) {
      RecuarCpu(g_jogo_ativo, cpu);
    }
    base::DictValue d;
    d.Set("jogo", jogo);
    d.Set("recuando", g_jogo_ativo);
    *new_url = ComoDados(Json(std::move(d)));
    return net::OK;
  }

  // Modo do navegador (Default, Gamer, Clean, Work): ler e trocar. O
  // ThemeService aplica a cor e o resto quando a preferência muda.
  if (da_extensao && caminho == "/modo" && prefs &&
      prefs->FindPreference("fyro.modo")) {
    if (net::GetValueForKeyInQuery(r.url, "nome", &valor) &&
        (valor == "default" || valor == "gamer" || valor == "clean" ||
         valor == "work")) {
      prefs->SetString("fyro.modo", valor);
    }
    int mbps = 0;
    if (net::GetValueForKeyInQuery(r.url, "rede", &valor) &&
        base::StringToInt(valor, &mbps) && mbps >= 0 && mbps <= 1000) {
      prefs->SetInteger("fyro.rede_mbps", mbps);
    }
    AplicarRede(contexto, prefs);
    base::DictValue d;
    d.Set("modo", prefs->GetString("fyro.modo"));
    d.Set("rede", prefs->GetInteger("fyro.rede_mbps"));
    *new_url = ComoDados(Json(std::move(d)));
    return net::OK;
  }
  return net::ERR_BLOCKED_BY_CLIENT;
}

// ---- Atualizações: listas do escudo e o próprio Fyro ------------------------

const net::NetworkTrafficAnnotationTag kAnotacao =
    net::DefineNetworkTrafficAnnotation("fyro_atualizacoes", R"(
      semantics {
        sender: "Fyro"
        description: "Baixa as listas do escudo e confere se há versão nova."
        trigger: "Ao abrir o navegador e a cada 6 horas."
        data: "Nenhum dado da pessoa: só pede arquivos públicos."
        destination: OTHER
      }
      policy { cookies_allowed: NO setting: "Sem opção." })");

std::unique_ptr<network::SimpleURLLoader> Pedido(const GURL& url) {
  auto pedido = std::make_unique<network::ResourceRequest>();
  pedido->url = url;
  pedido->credentials_mode = network::mojom::CredentialsMode::kOmit;
  return network::SimpleURLLoader::Create(std::move(pedido), kAnotacao);
}

std::string Opcao(const char* nome) {
  return base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(nome);
}

// Uma lista baixada só vale se parece uma lista de filtros de verdade.
bool PareceLista(const base::FilePath& arquivo) {
  std::string texto;
  if (!base::ReadFileToStringWithMaxSize(arquivo, &texto, 30 * 1024 * 1024) ||
      texto.size() < 1024) {
    return false;
  }
  return base::StartsWith(texto, "[Adblock") || base::StartsWith(texto, "!") ||
         texto.find("\n||") != std::string::npos;
}

void TrocarMotor(std::optional<Motor> m) {
  Estado& e = Est();
  if (!m || e.fase != Estado::kPronto) {
    return;
  }
  Motor velho = e.motor;
  e.motor = *m;
  if (velho.liberar && velho.motor) {
    velho.liberar(const_cast<void*>(velho.motor));
  }
}

// Baixa as listas uma a uma para "<nome>.novo"; as que chegarem inteiras
// substituem as antigas, e o motor é montado de novo com elas.
void BaixarLista(size_t i, std::unique_ptr<network::SimpleURLLoader> atual) {
  Estado& e = Est();
  if (i >= std::size(kListas)) {
    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock(), base::TaskPriority::BEST_EFFORT},
        base::BindOnce(
            [](base::FilePath pasta) -> std::optional<Motor> {
              bool alguma = false;
              for (const Lista& l : kListas) {
                const base::FilePath novo =
                    pasta.AppendASCII(std::string(l.nome) + ".novo");
                if (PareceLista(novo) &&
                    base::ReplaceFile(novo, pasta.AppendASCII(l.nome), nullptr)) {
                  alguma = true;
                }
                base::DeleteFile(novo);
              }
              base::WriteFile(pasta.AppendASCII("atualizado"),
                              base::NumberToString(
                                  base::Time::Now().InSecondsFSinceUnixEpoch()));
              return alguma ? Carregar(pasta) : std::nullopt;
            },
            e.listas_do_usuario),
        base::BindOnce(&TrocarMotor));
    return;
  }
  std::string base_url = Opcao("fyro-listas");  // só para os testes
  const GURL url = base_url.empty() ? GURL(kListas[i].url)
                                    : GURL(base_url + kListas[i].nome);
  auto pedido = Pedido(url);
  auto* bruto = pedido.get();
  bruto->DownloadToFile(
      e.rede.get(),
      base::BindOnce(
          [](size_t i, std::unique_ptr<network::SimpleURLLoader> p,
             base::FilePath) { BaixarLista(i + 1, nullptr); },
          i, std::move(pedido)),
      e.listas_do_usuario.AppendASCII(std::string(kListas[i].nome) + ".novo"),
      30 * 1024 * 1024);
}

void AtualizarListas() {
  Estado& e = Est();
  base::ThreadPool::PostTaskAndReplyWithResult(
      FROM_HERE, {base::MayBlock(), base::TaskPriority::BEST_EFFORT},
      base::BindOnce(
          [](base::FilePath pasta) {
            base::CreateDirectory(pasta);
            std::string quando;
            double s = 0;
            // Uma vez por dia basta (com folga de 2 horas).
            return !(base::ReadFileToString(pasta.AppendASCII("atualizado"),
                                            &quando) &&
                     base::StringToDouble(quando, &s) &&
                     base::Time::Now() -
                             base::Time::FromSecondsSinceUnixEpoch(s) <
                         base::Hours(22));
          },
          e.listas_do_usuario),
      base::BindOnce([](bool precisa) {
        if (precisa || !Opcao("fyro-listas").empty()) {
          BaixarLista(0, nullptr);
        }
      }));
}

// O Fyro instalado por usuário (em AppData) se atualiza sozinho: baixa o
// instalador do Release novo e roda. O instalador troca os arquivos e o
// navegador mostra "Reiniciar para atualizar", como no Chrome.
bool InstaladoPorUsuario() {
  base::FilePath exe, appdata;
  return base::PathService::Get(base::DIR_EXE, &exe) &&
         base::PathService::Get(base::DIR_LOCAL_APP_DATA, &appdata) &&
         appdata.IsParent(exe);
}

void Instalar(std::unique_ptr<network::SimpleURLLoader>, std::string versao,
              base::FilePath baixado) {
  if (baixado.empty()) {
    return;
  }
  base::ThreadPool::PostTaskAndReplyWithResult(
      FROM_HERE, {base::MayBlock(), base::TaskPriority::BEST_EFFORT},
      base::BindOnce(
          [](base::FilePath baixado) {
            const base::FilePath exe =
                baixado.DirName().AppendASCII("fyro_atualizacao.exe");
            if (!base::ReplaceFile(baixado, exe, nullptr)) {
              return false;
            }
            base::CommandLine cmd(exe);
            cmd.AppendSwitch("do-not-launch-chrome");
            base::LaunchOptions opcoes;
            opcoes.wait = true;
            opcoes.start_hidden = true;
            base::Process p = base::LaunchProcess(cmd, opcoes);
            int codigo = -1;
            const bool ok = p.IsValid() && p.WaitForExit(&codigo);
            base::DeleteFile(exe);
            return ok && codigo == 0;
          },
          baixado),
      base::BindOnce(
          [](std::string versao, bool ok) {
            if (ok) {
              Est().versao_nova = versao;
            }
          },
          versao));
}

void ProcurarVersao() {
  Estado& e = Est();
  const bool teste = !Opcao("fyro-atualizacoes").empty();
  if (!e.versao_nova.empty() || (!teste && !InstaladoPorUsuario())) {
    return;
  }
  const GURL url(teste ? Opcao("fyro-atualizacoes")
                       : "https://api.github.com/repos/marcaobigz/"
                         "fyro-browser/releases/latest");
  auto pedido = Pedido(url);
  auto* bruto = pedido.get();
  bruto->DownloadToString(
      e.rede.get(),
      base::BindOnce(
          [](std::unique_ptr<network::SimpleURLLoader>,
             std::optional<std::string> corpo) {
            if (!corpo) {
              return;
            }
            std::optional<base::DictValue> r =
                base::JSONReader::ReadDict(*corpo, base::JSON_PARSE_RFC);
            const std::string* tag = r ? r->FindString("tag_name") : nullptr;
            const base::ListValue* arquivos = r ? r->FindList("assets") : nullptr;
            if (!tag || !arquivos) {
              return;
            }
            const base::Version nova(
                base::TrimString(*tag, "v", base::TRIM_LEADING));
            if (!nova.IsValid() ||
                nova.CompareTo(version_info::GetVersion()) <= 0) {
              return;
            }
            for (const base::Value& a : *arquivos) {
              const std::string* nome =
                  a.is_dict() ? a.GetDict().FindString("name") : nullptr;
              const std::string* link =
                  a.is_dict() ? a.GetDict().FindString("browser_download_url")
                              : nullptr;
              if (nome && link &&
                  base::EndsWith(*nome, "_instalador_x64.exe")) {
                auto baixar = Pedido(GURL(*link));
                auto* b = baixar.get();
                b->DownloadToTempFile(
                    Est().rede.get(),
                    base::BindOnce(&Instalar, std::move(baixar),
                                   nova.GetString()),
                    500 * 1024 * 1024);
                return;
              }
            }
          },
          std::move(pedido)),
      network::SimpleURLLoader::kMaxBoundedStringDownloadSize);
}

void Atualizar() {
  AtualizarListas();
  ProcurarVersao();
}

// Começa uma vez, no primeiro pedido do perfil principal.
void ComecarAtualizacoes(content::BrowserContext* contexto) {
  Estado& e = Est();
  if (e.rede || !contexto || contexto->IsOffTheRecord() ||
      base::CommandLine::ForCurrentProcess()->HasSwitch("fyro-sem-atualizar")) {
    return;
  }
  e.rede = contexto->GetDefaultStoragePartition()
               ->GetURLLoaderFactoryForBrowserProcess();
  e.relogio.Start(FROM_HERE, base::Hours(6), base::BindRepeating(&Atualizar));
  // Um minuto depois de abrir, para não competir com as primeiras páginas.
  const bool teste =
      !Opcao("fyro-atualizacoes").empty() || !Opcao("fyro-listas").empty();
  base::SequencedTaskRunner::GetCurrentDefault()->PostDelayedTask(
      FROM_HERE, base::BindOnce(&Atualizar),
      teste ? base::Seconds(2) : base::Minutes(1));
}

}  // namespace

int AoPedir(content::BrowserContext* contexto,
            const WebRequestInfo& r,
            GURL* new_url) {
  Estado& e = Est();
  if (e.fase == Estado::kNada && contexto && !contexto->IsOffTheRecord()) {
    // As listas baixadas ficam em "User Data/escudo-listas".
    e.listas_do_usuario =
        contexto->GetPath().DirName().AppendASCII("escudo-listas");
  }
  Iniciar();
  ComecarAtualizacoes(contexto);

  if (r.url.host() == kEndereco) {
    return Responder(contexto, r, new_url);
  }
  if (r.web_request_type == WebRequestResourceType::MAIN_FRAME) {
    if (r.frame_data.tab_id >= 0) {
      e.site_da_aba[r.frame_data.tab_id] = Site(r.url);
    }
    return net::OK;  // a página em si nunca é bloqueada
  }
  if (e.fase != Estado::kPronto ||
      !(r.url.SchemeIsHTTPOrHTTPS() || r.url.SchemeIsWSOrWSS())) {
    return net::OK;
  }
  // Pedidos das extensões e do próprio navegador ficam de fora.
  const GURL origem = r.initiator ? r.initiator->GetURL() : GURL();
  if (origem.is_valid() ? !origem.SchemeIsHTTPOrHTTPS()
                        : r.web_request_type != WebRequestResourceType::SUB_FRAME) {
    return net::OK;
  }
  if (Pausado(SiteDoPedido(r))) {
    return net::OK;
  }

  char* nova = nullptr;
  const int resposta = e.motor.verificar(
      e.motor.motor, r.url.spec().c_str(),
      origem.is_valid() ? origem.spec().c_str() : "",
      WebRequestResourceTypeToString(r.web_request_type), &nova);
  if (nova) {
    const GURL destino(nova);
    e.motor.soltar(nova);
    if (resposta == kRedireciona && destino.is_valid()) {
      *new_url = destino;
      return net::OK;
    }
  }
  return resposta == kBloqueia ? net::ERR_BLOCKED_BY_CLIENT : net::OK;
}

}  // namespace extensions::fyro_escudo
