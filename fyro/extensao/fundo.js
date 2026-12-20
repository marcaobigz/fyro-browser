// Parte do painel do Fyro que roda em segundo plano.
import { normalizeSettings, effectiveRules, isLowEndMachine, isKeptAwake, DEFAULT_SETTINGS } from './lib/settings.js';
import { pickTabsToSleep } from './lib/sleep-policy.js';
import { parseScamList, rulesFor, SCAM_LIST_URL, SCAM_LIST_MAX_BYTES } from './lib/scam-list.js';
import { memoryFromProcesses } from './lib/memoria.js';

// O modo fica numa preferência do navegador; perguntamos pelo endereço que o próprio
// navegador responde (fyro-escudo.invalid), sem sair do computador.
async function modo(nome, rede) {
  try {
    const q = new URLSearchParams();
    if (nome) q.set('nome', nome);
    if (Number.isInteger(rede)) q.set('rede', String(rede));
    const r = await (await fetch(`https://fyro-escudo.invalid/modo?${q}`)).json();
    await chrome.storage.local.set({ modo: r.modo, rede: r.rede });
    return { modo: r.modo, rede: r.rede };
  } catch {
    const s = await chrome.storage.local.get(['modo', 'rede']);
    return { modo: s.modo ?? 'default', rede: s.rede ?? 0 };
  }
}

/** Hot Tabs: põe para dormir a aba de fundo que mais gasta memória. */
async function sleepHeaviest() {
  const [settings, tabs, memory] = await Promise.all([loadSettings(), chrome.tabs.query({}), readMemory()]);
  const heaviest = tabs.filter((t) => !t.active && !t.discarded && memory.byTab[t.id] && !isKeptAwake(t.url ?? '', settings.keepAwake))
    .sort((a, b) => memory.byTab[b.id] - memory.byTab[a.id])[0];
  if (!heaviest || !(await chrome.tabs.discard(heaviest.id))) return null;
  const { freedMb = 0 } = await chrome.storage.local.get('freedMb');
  await chrome.storage.local.set({ freedMb: freedMb + memory.byTab[heaviest.id] });
  return heaviest.id;
}

async function loadSettings() {
  const { settings } = await chrome.storage.local.get('settings');
  if (settings) return normalizeSettings(settings);
  const { capacity } = await chrome.system.memory.getInfo();
  return { ...DEFAULT_SETTINGS, lowEndMode: isLowEndMachine(capacity) };
}

const readMemory = async () => memoryFromProcesses(await chrome.processes.getProcessInfo([], true));

/** Confere as regras e põe para dormir as abas escolhidas. Devolve os ids. */
async function checkSleep() {
  const [settings, tabs, memory] = await Promise.all([loadSettings(), chrome.tabs.query({}), readMemory()]);
  const candidates = tabs.map((t) => ({
    id: t.id,
    active: t.active,
    sleeping: t.discarded,
    audible: t.audible ?? false,
    keepAwake: isKeptAwake(t.url ?? '', settings.keepAwake),
    lastActiveAt: t.lastAccessed ?? Date.now(),
    memoryMb: memory.byTab[t.id],
  }));
  // No modo Gamer valem as regras apertadas do Modo PC fraco, para sobrar RAM para o jogo.
  const { modo: atual } = await chrome.storage.local.get('modo');
  const regras = effectiveRules({ ...settings, lowEndMode: settings.lowEndMode || atual === 'gamer' });
  const ids = pickTabsToSleep(candidates, { ...regras, totalMb: memory.totalMb }, Date.now());
  let freed = 0;
  for (const id of ids) {
    try {
      if (await chrome.tabs.discard(id)) freed += memory.byTab[id] ?? 0;
    } catch { /* a aba fechou nesse meio tempo */ }
  }
  if (freed > 0) {
    const { freedMb = 0 } = await chrome.storage.local.get('freedMb');
    await chrome.storage.local.set({ freedMb: freedMb + freed });
  }
  return ids;
}

/** Soma no relatório de economia do modo jogo. */
async function addToReport(changes) {
  const { report = {} } = await chrome.storage.local.get('report');
  for (const [k, v] of Object.entries(changes)) report[k] = (report[k] ?? 0) + v;
  await chrome.storage.local.set({ report });
}

/**
 * Jogo aberto: o navegador recua. Põe as abas de fundo para dormir, pausa os downloads e
 * (no navegador) liga o limite de rede. Quando o jogo fecha, os downloads voltam.
 */
async function checkGame() {
  const settings = await loadSettings();
  let game = false;
  try {
    const r = await fetch(`https://fyro-escudo.invalid/jogo?recuar=${settings.autoGame ? 1 : 0}&cpu=${settings.cpuLimitPct ?? 0}`);
    game = (await r.json()).jogo === true;
  } catch { /* navegador sem o escudo nativo: não detecta */ }
  const backOff = game && settings.autoGame;
  const { inGame = null, pausedDownloads = [] } = await chrome.storage.local.get(['inGame', 'pausedDownloads']);
  await chrome.storage.local.set({ gameOpen: game });
  if (backOff && !inGame) {
    const downloads = await chrome.downloads.search({ state: 'in_progress', paused: false });
    const paused = [];
    for (const d of downloads) {
      try { await chrome.downloads.pause(d.id); paused.push(d.id); } catch { /* terminou nesse meio tempo */ }
    }
    const [tabs, memory] = await Promise.all([chrome.tabs.query({}), readMemory()]);
    let slept = 0, freed = 0;
    for (const t of tabs) {
      if (t.active || t.discarded || t.audible || isKeptAwake(t.url ?? '', settings.keepAwake)) continue;
      try { if (await chrome.tabs.discard(t.id)) { slept += 1; freed += memory.byTab[t.id] ?? 0; } } catch { /* fechou */ }
    }
    await chrome.storage.local.set({ inGame: Date.now(), pausedDownloads: paused });
    await addToReport({ games: 1, downloadsPaused: paused.length, tabsSlept: slept, freedMb: freed });
  } else if (!backOff && inGame) {
    for (const id of pausedDownloads) {
      try { await chrome.downloads.resume(id); } catch { /* cancelado pela pessoa */ }
    }
    await chrome.storage.local.set({ inGame: null, pausedDownloads: [] });
    await addToReport({ gameMinutes: Math.round((Date.now() - inGame) / 60_000) });
  }
}

/** Ping aproximado: o menor de 3 pedidos pequenos a um servidor da Cloudflare. */
async function measurePing() {
  const times = [];
  for (let i = 0; i < 3; i++) {
    const t = performance.now();
    try { await fetch(`https://cloudflare.com/cdn-cgi/trace?${Math.random()}`, { cache: 'no-store' }); } catch { return null; }
    times.push(performance.now() - t);
  }
  return Math.round(Math.min(...times));
}

async function applyScamList(text) {
  const domains = parseScamList(text);
  const old = await chrome.declarativeNetRequest.getDynamicRules();
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: old.map((r) => r.id), addRules: rulesFor(domains) });
  await chrome.storage.local.set({ scamCount: domains.size });
}

/** Baixa a lista. Sem internet, as regras já gravadas continuam valendo. */
async function updateScamList() {
  try {
    const response = await fetch(SCAM_LIST_URL, { cache: 'no-cache' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const text = await response.text();
    if (text.length > SCAM_LIST_MAX_BYTES) throw new Error('lista grande demais');
    await applyScamList(text);
  } catch (error) {
    console.warn('Lista de golpes não atualizada:', error);
    if ((await chrome.declarativeNetRequest.getDynamicRules()).length === 0) await applyScamList('');
  }
}

/** "Abrir mesmo assim": vale só até fechar o navegador. */
async function allowScam(domain) {
  const rules = await chrome.declarativeNetRequest.getSessionRules();
  const id = Math.max(0, ...rules.map((r) => r.id)) + 1;
  await chrome.declarativeNetRequest.updateSessionRules({
    addRules: [{ id, priority: 20, action: { type: 'allow' }, condition: { requestDomains: [domain], resourceTypes: ['main_frame'] } }],
  });
}

async function panelState() {
  const [settings, tabs, memory, saved] = await Promise.all([
    loadSettings(), chrome.tabs.query({}), readMemory(), chrome.storage.local.get(['freedMb', 'scamCount', 'modo', 'rede', 'gameOpen', 'inGame', 'report']),
  ]);
  return {
    settings,
    modo: saved.modo ?? 'default',
    rede: saved.rede ?? 0,
    gameOpen: saved.gameOpen ?? false,
    inGame: Boolean(saved.inGame),
    report: saved.report ?? {},
    totalMb: memory.totalMb,
    freedMb: saved.freedMb ?? 0,
    scamCount: saved.scamCount ?? 0,
    tabs: tabs.map((t) => ({ id: t.id, windowId: t.windowId, title: t.title ?? '', active: t.active, sleeping: t.discarded, mb: memory.byTab[t.id] ?? null })),
  };
}

const handlers = {
  estado: () => panelState(),
  preferencias: async (m) => {
    await chrome.storage.local.set({ settings: normalizeSettings(m.settings, await loadSettings()) });
    return panelState();
  },
  conferir: () => checkSleep(),
  modo: (m) => modo(m.nome, m.rede),
  pesada: () => sleepHeaviest(),
  ping: () => measurePing(),
  jogo: () => checkGame(),
  liberarGolpe: async (m, sender) => {
    // Só a tela de aviso do Fyro pode liberar, e só um domínio que está na lista.
    if (!sender.url?.startsWith(chrome.runtime.getURL('aviso/aviso.html'))) return false;
    const rules = await chrome.declarativeNetRequest.getDynamicRules();
    if (!rules.some((r) => r.condition.requestDomains?.includes(m.domain))) return false;
    await allowScam(m.domain);
    return true;
  },
};

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  const handler = Object.hasOwn(handlers, message?.tipo) ? handlers[message.tipo] : null;
  if (sender.id !== chrome.runtime.id || !handler) return false;
  Promise.resolve(handler(message, sender)).then((value) => reply({ ok: true, value }), (e) => reply({ ok: false, error: String(e) }));
  return true;
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === 'dormir') void checkSleep();
  if (alarm.name === 'jogo') void checkGame();
  if (alarm.name === 'golpes') void updateScamList();
});

async function start() {
  await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  await chrome.alarms.create('dormir', { periodInMinutes: 0.5 });
  await chrome.alarms.create('jogo', { periodInMinutes: 0.5 });
  await chrome.alarms.create('golpes', { periodInMinutes: 24 * 60 });
  await modo();
  await updateScamList();
}
chrome.runtime.onInstalled.addListener(() => void start());
chrome.runtime.onStartup.addListener(() => void start());
