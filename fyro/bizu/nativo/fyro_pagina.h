// Copyright 2026 BigZ Studio. Licença MPL-2.0.

#ifndef CHROME_RENDERER_FYRO_PAGINA_H_
#define CHROME_RENDERER_FYRO_PAGINA_H_

namespace content {
class RenderFrame;
}

namespace fyro {

// Esconde anúncios e roda os scriptlets do escudo nesta página (no começo do
// documento, antes dos scripts do site).
void RodarEscudoNaPagina(content::RenderFrame* render_frame);

}  // namespace fyro

#endif  // CHROME_RENDERER_FYRO_PAGINA_H_
