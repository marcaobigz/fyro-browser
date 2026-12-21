// Copyright 2026 BigZ Studio. Licença MPL-2.0.
//
// Escudo nativo do Fyro: decide sobre cada pedido de rede no próprio navegador,
// com o motor em Rust (fyro_escudo.dll, feito com o adblock-rust).

#ifndef EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_
#define EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_

#include <cstdint>
#include <string>

class GURL;

namespace content {
class BrowserContext;
}

namespace extensions {

struct WebRequestInfo;

namespace fyro_escudo {

// Chamado antes das extensões verem o pedido. Devolve net::ERR_BLOCKED_BY_CLIENT
// para bloquear, ou net::OK. Com net::OK, `*new_url` pode receber um destino novo
// (um recurso neutro no lugar de um anúncio, ou a resposta das perguntas da
// extensão do escudo ao endereço fyro-escudo.invalid).
int AoPedir(content::BrowserContext* browser_context,
            const WebRequestInfo& request,
            GURL* new_url);

// Para as ferramentas do Fyro (chrome/browser/ui/webui/fyro).
// Há um jogo (ou outro programa) em tela cheia que não é o Fyro?
bool JogoNaTela();

// Versão nova já instalada, esperando o navegador reiniciar (ou vazio).
std::string VersaoNova();

// O escudo já carregou as listas?
bool Pronto();
// Escudo desligado neste site (até fechar o navegador)? site = "exemplo.com".
bool SitePausado(const std::string& site);
// Liga ou desliga o escudo no site; devolve se ficou desligado.
bool AlternarPausa(const std::string& site);
// Anúncios e rastreadores bloqueados na página aberta nesta aba.
int BloqueadosNaAba(int aba);
// Liga ou desliga o recuo: prioridade baixa, teto de CPU por aba (0 = sem
// teto) e o limite de rede. Repetir de tempos em tempos pega as abas novas.
void Recuar(content::BrowserContext* browser_context, bool recuar, int cpu);
// Aplica o limite de rede do modo atual (depois de trocar o modo).
void AplicarRedeDoModo(content::BrowserContext* browser_context);
// Pedidos bloqueados desde que o navegador abriu, e uma estimativa dos bytes
// que deixaram de ser baixados.
int64_t Bloqueados();
int64_t BytesPoupados();

}  // namespace fyro_escudo
}  // namespace extensions

#endif  // EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_
