// Roda em cada página antes dos scripts do site. Pergunta ao motor do escudo (dentro do
// navegador, pelo endereço fyro-escudo.invalid) o que fazer nesta página.
const ESCUDO = 'https://fyro-escudo.invalid';
const css = (seletores) => seletores.map((s) => `${s}{display:none!important}`).join('\n');
const esconder = (seletores) => {
  if (seletores?.length) chrome.runtime.sendMessage({ esconder: css(seletores) }, () => void chrome.runtime.lastError);
};
let generico = false;
let excecoes = [];

// 1) Scriptlets e seletores deste site. Os scriptlets desarmam anúncios que ficam dentro da
//    página (o YouTube depende deles) e só funcionam ANTES dos scripts do site, por isso o
//    pedido é síncrono.
if (/^https?:$/.test(location.protocol)) {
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
  } catch { /* escudo ainda carregando, ou desligado aqui */ }
}

// 2) Seletores genéricos (".ad_container" e afins): contamos ao motor quais classes e ids
//    existem na página. Espera o navegador ficar livre e só manda o que ainda não mandou.
const MAX_WAIT_MS = 1000;
const MAX_ROOTS = 512;
const LOTE = 400;
const seen = new Set();
let batches = [];
let scheduled = false;

async function ask(classes, ids) {
  for (let i = 0; i < Math.max(classes.length, ids.length); i += LOTE) {
    const d = JSON.stringify({ classes: classes.slice(i, i + LOTE), ids: ids.slice(i, i + LOTE), excecoes });
    try {
      esconder(await (await fetch(`${ESCUDO}/classes?d=${encodeURIComponent(d)}`)).json());
    } catch { return; }
  }
}

function scan(roots) {
  const ids = [], classes = [];
  const add = (list, kind, value) => {
    const key = kind + value;
    if (value && !seen.has(key)) { seen.add(key); list.push(value); }
  };
  const read = (el) => {
    add(ids, '#', el.getAttribute('id'));
    for (const c of el.classList) add(classes, '.', c);
  };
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
    for (const m of mutations) for (const node of m.addedNodes) if (node.nodeType === 1 && node.isConnected) roots.add(node);
    if (roots.size > MAX_ROOTS) break;
  }
  batches = [];
  scheduled = false;
  scan(roots.size > MAX_ROOTS ? [document.documentElement] : roots);
}

function onMutations(mutations) {
  batches.push(mutations);
  if (scheduled) return;
  scheduled = true;
  setTimeout(() => requestIdleCallback(flush, { timeout: MAX_WAIT_MS }), 200);
}

if (generico) {
  addEventListener('DOMContentLoaded', () => {
    scan([document.documentElement]);
    const observer = new MutationObserver(onMutations);
    observer.observe(document.documentElement, { childList: true, subtree: true });
    addEventListener('pagehide', (e) => { if (!e.persisted) observer.disconnect(); });
  }, { once: true });
}
