// Copyright 2026 BigZ Studio. Licença MPL-2.0.
//
// Escudo nativo do Fyro: decide sobre cada pedido de rede no próprio navegador,
// com o motor em Rust (fyro_escudo.dll, feito com o adblock-rust).

#ifndef EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_
#define EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_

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

}  // namespace fyro_escudo
}  // namespace extensions

#endif  // EXTENSIONS_BROWSER_API_WEB_REQUEST_FYRO_ESCUDO_H_
