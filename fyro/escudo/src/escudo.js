// Escudo do Fyro. O motor fica dentro do navegador (Rust, com o adblock-rust) e decide
// sobre cada pedido antes desta extensão. Aqui ficam só o botão, o contador no ícone e o
// CSS que esconde os espaços de anúncio. As perguntas ao motor vão para o endereço
// fyro-escudo.invalid, que o próprio navegador responde: nada sai do computador.
const ESCUDO = 'https://fyro-escudo.invalid';
const paused = new Set();
// O service worker pode ser reiniciado: a lista de sites desligados fica na sessão.
chrome.storage.session.get('paused', (r) => { for (const s of r?.paused ?? []) paused.add(s); });
const savePaused = () => chrome.storage.session.set({ paused: [...paused] });
const siteByTab = new Map();
const countByTab = new Map();

const siteFromUrl = (url) => {
  try {
    const u = new URL(url);
    return /^https?:$/.test(u.protocol) ? u.hostname.replace(/^www\./, '').toLowerCase() : null;
  } catch { return null; }
};
const isPaused = (tabId) => paused.has(siteByTab.get(tabId));
const ask = async (path, site) => (await fetch(`${ESCUDO}/${path}?site=${encodeURIComponent(site)}`)).json();

function showCount(tabId) {
  const text = isPaused(tabId) ? 'off' : String(countByTab.get(tabId) || '');
  chrome.action.setBadgeText({ tabId, text }, () => void chrome.runtime.lastError);
}
function count(d) {
  if (d.tabId < 0 || d.type === 'main_frame' || d.url.startsWith(ESCUDO)) return;
  countByTab.set(d.tabId, (countByTab.get(d.tabId) ?? 0) + 1);
  showCount(d.tabId);
}

// O motor bloqueou (erro) ou trocou o arquivo por um inofensivo (endereço data:).
chrome.webRequest.onErrorOccurred.addListener((d) => {
  if (d.error === 'net::ERR_BLOCKED_BY_CLIENT') count(d);
}, { urls: ['<all_urls>'] });
chrome.webRequest.onBeforeRedirect.addListener((d) => {
  if (d.redirectUrl.startsWith('data:')) count(d);
}, { urls: ['http://*/*', 'https://*/*'] });

chrome.webRequest.onBeforeRequest.addListener((d) => {
  siteByTab.set(d.tabId, siteFromUrl(d.url));
  countByTab.delete(d.tabId);
}, { urls: ['http://*/*', 'https://*/*'], types: ['main_frame'] });
chrome.tabs.onUpdated.addListener((tabId, info) => { if (info.status) showCount(tabId); });
chrome.tabs.onRemoved.addListener((tabId) => { siteByTab.delete(tabId); countByTab.delete(tabId); });

// CSS de esconder que a página mandou (veja pagina.js). Como CSS do usuário, o site não o desfaz.
chrome.runtime.onMessage.addListener((m, sender) => {
  if (m?.esconder && sender.tab && !isPaused(sender.tab.id)) {
    chrome.scripting.insertCSS({
      target: { tabId: sender.tab.id, frameIds: [sender.frameId] }, css: m.esconder, origin: 'USER',
    }).catch(() => {});
  }
});

/** Liga ou desliga o escudo no site. Vale até fechar o navegador. */
self.togglePause = async (tab) => {
  const site = siteFromUrl(tab.url ?? '');
  if (!site) return;
  siteByTab.set(tab.id, site);
  const { pausado } = await ask('pausa', site);
  if (pausado) paused.add(site); else paused.delete(site);
  savePaused();
  chrome.tabs.reload(tab.id);
};
chrome.action.onClicked.addListener(self.togglePause);
chrome.tabs.query({}, (tabs) => { for (const t of tabs) siteByTab.set(t.id, siteFromUrl(t.url ?? '')); });

// Espera o motor montar as listas (uns décimos de segundo depois de abrir o navegador).
(async function esperar(tentativa = 0) {
  try {
    const estado = await ask('estado', '');
    if (estado.pronto) { self.escudoPronto = true; return; }
    if (estado.falhou) { console.error('Escudo: o motor não carregou.'); return; }
  } catch (e) { if (tentativa > 50) console.error('Escudo:', e); }
  setTimeout(() => esperar(tentativa + 1), 200);
})();
