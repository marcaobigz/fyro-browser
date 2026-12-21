// Copyright 2026 BigZ Studio. Licença MPL-2.0.
//
// Escudo do Fyro dentro de cada página, sem extensão: antes dos scripts do
// site, pergunta ao motor (pelo endereço fyro-escudo.invalid, que o próprio
// navegador responde) o que esconder e quais scriptlets rodar. O CSS entra como
// estilo do usuário, que o site não consegue desfazer.

#include "chrome/renderer/fyro_pagina.h"

#include "chrome/common/chrome_isolated_world_ids.h"
#include "content/public/renderer/render_frame.h"
#include "third_party/blink/public/platform/web_isolated_world_info.h"
#include "third_party/blink/public/platform/web_security_origin.h"
#include "third_party/blink/public/platform/web_string.h"
#include "third_party/blink/public/platform/scheduler/web_agent_group_scheduler.h"
#include "third_party/blink/public/web/web_css_origin.h"
#include "third_party/blink/public/web/web_document.h"
#include "third_party/blink/public/web/web_local_frame.h"
#include "third_party/blink/public/web/web_script_source.h"
#include "url/gurl.h"
#include "url/origin.h"
#include "v8/include/v8.h"

namespace fyro {
namespace {

constexpr int kMundo = ISOLATED_WORLD_ID_CHROME_INTERNAL;

// O mesmo que a antiga extensão fazia (escudo/src/pagina.js).
constexpr char kScript[] = R"JS((() => {
const ESCUDO = 'https://fyro-escudo.invalid';
const esconder = (seletores) => {
  if (seletores?.length) fyroEsconder(seletores.map((s) => `${s}{display:none!important}`).join('\n'));
};
let generico = false;
let excecoes = [];
try {
  const xhr = new XMLHttpRequest();
  xhr.open('GET', `${ESCUDO}/pagina?url=${encodeURIComponent(location.href)}`, false);
  xhr.send();
  const r = JSON.parse(xhr.responseText || '{}');
  if (r.script) {
    const script = document.createElement('script');
    script.textContent = `try{${r.script}\n}catch(e){}`;
    (document.head || document.documentElement).append(script);
    script.remove();
  }
  esconder(r.esconder);
  generico = !!r.generico;
  excecoes = r.excecoes ?? [];
} catch { return; }
if (!generico) return;
const LOTE = 400;
const seen = new Set();
let batches = [];
let scheduled = false;
async function ask(classes, ids) {
  for (let i = 0; i < Math.max(classes.length, ids.length); i += LOTE) {
    const d = JSON.stringify({ classes: classes.slice(i, i + LOTE), ids: ids.slice(i, i + LOTE), excecoes });
    try { esconder(await (await fetch(`${ESCUDO}/classes?d=${encodeURIComponent(d)}`)).json()); } catch { return; }
  }
}
function scan(roots) {
  const ids = [], classes = [];
  const add = (list, kind, value) => { const k = kind + value; if (value && !seen.has(k)) { seen.add(k); list.push(value); } };
  const read = (el) => { add(ids, '#', el.getAttribute('id')); for (const c of el.classList) add(classes, '.', c); };
  for (const root of roots) {
    if (!root.isConnected) continue;
    read(root);
    for (const el of root.querySelectorAll('[id],[class]')) read(el);
  }
  if (ids.length || classes.length) ask(classes, ids);
}
function flush() {
  const roots = new Set();
  for (const mutations of batches) {
    for (const m of mutations) for (const n of m.addedNodes) if (n.nodeType === 1 && n.isConnected) roots.add(n);
    if (roots.size > 512) break;
  }
  batches = [];
  scheduled = false;
  scan(roots.size > 512 ? [document.documentElement] : roots);
}
addEventListener('DOMContentLoaded', () => {
  scan([document.documentElement]);
  const observer = new MutationObserver((mutations) => {
    batches.push(mutations);
    if (scheduled) return;
    scheduled = true;
    setTimeout(() => requestIdleCallback(flush, { timeout: 1000 }), 200);
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });
  addEventListener('pagehide', (e) => { if (!e.persisted) observer.disconnect(); });
}, { once: true });
})();)JS";

// fyroEsconder(css): põe o CSS como estilo do usuário no documento.
void Esconder(const v8::FunctionCallbackInfo<v8::Value>& info) {
  if (info.Length() < 1 || !info[0]->IsString()) {
    return;
  }
  blink::WebLocalFrame* frame = blink::WebLocalFrame::FrameForCurrentContext();
  if (!frame) {
    return;
  }
  v8::String::Utf8Value css(info.GetIsolate(), info[0]);
  if (*css && css.length() > 0) {
    frame->GetDocument().InsertStyleSheet(
        blink::WebString::FromUtf8(std::string_view(*css, css.length())),
        nullptr, blink::WebCssOrigin::kUser);
  }
}

}  // namespace

void RodarEscudoNaPagina(content::RenderFrame* render_frame) {
  blink::WebLocalFrame* frame = render_frame->GetWebFrame();
  const GURL url(frame->GetDocument().Url());
  if (!url.SchemeIsHTTPOrHTTPS()) {
    return;
  }
  static bool configurado = false;
  if (!configurado) {
    configurado = true;
    // O mundo isolado fala como fyro-escudo.invalid: as perguntas ao motor são
    // do mesmo site e a política de segurança da página não as barra.
    blink::WebIsolatedWorldInfo mundo;
    mundo.security_origin = blink::WebSecurityOrigin::Create(
        GURL("https://fyro-escudo.invalid/"));
    mundo.content_security_policy =
        blink::WebString::FromUtf8("script-src 'self'; object-src 'none'");
    mundo.human_readable_name = blink::WebString::FromUtf8("Fyro: escudo");
    blink::SetIsolatedWorldInfo(kMundo, mundo);
  }
  v8::Isolate* isolate = frame->GetAgentGroupScheduler()->Isolate();
  v8::HandleScope escopo(isolate);
  // Cria o mundo (se ainda não existe) e dá a ele a função fyroEsconder.
  std::ignore = frame->ExecuteScriptInIsolatedWorldAndReturnValue(
      kMundo, blink::WebScriptSource(blink::WebString::FromUtf8("0")),
      blink::BackForwardCacheAware::kAllow);
  v8::Local<v8::Context> contexto =
      frame->GetScriptContextFromWorldId(isolate, kMundo);
  if (contexto.IsEmpty()) {
    return;
  }
  {
    v8::Context::Scope dentro(contexto);
    v8::Local<v8::Function> funcao;
    if (!v8::Function::New(contexto, &Esconder).ToLocal(&funcao) ||
        contexto->Global()
            ->Set(contexto,
                  v8::String::NewFromUtf8Literal(isolate, "fyroEsconder"),
                  funcao)
            .IsNothing()) {
      return;
    }
  }
  frame->ExecuteScriptInIsolatedWorld(
      kMundo, blink::WebScriptSource(blink::WebString::FromUtf8(kScript)),
      blink::BackForwardCacheAware::kAllow);
}

}  // namespace fyro
