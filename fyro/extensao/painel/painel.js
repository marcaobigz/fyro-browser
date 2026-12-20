import { SLEEP_OPTIONS_MINUTES, RAM_LIMIT_OPTIONS_MB, CPU_LIMIT_OPTIONS_PCT } from '../lib/settings.js';
const $ = (id) => document.getElementById(id);

async function ask(tipo, extra = {}) {
  const r = await chrome.runtime.sendMessage({ tipo, ...extra });
  if (!r?.ok) throw new Error(r?.error ?? 'sem resposta');
  return r.value;
}

function fill(select, options, label) {
  select.append(new Option('nunca', ''), ...options.map((v) => new Option(label(v), String(v))));
}
fill($('sleep'), SLEEP_OPTIONS_MINUTES, (v) => `${v} minutos`);
fill($('limit'), RAM_LIMIT_OPTIONS_MB, (v) => `${(v / 1024).toLocaleString('pt-BR')} GB`);
$('limit').options[0].text = 'sem limite';
fill($('cpu'), CPU_LIMIT_OPTIONS_PCT, (v) => `até ${v}%`);
$('cpu').options[0].text = 'sem limite';

const NOTAS = {
  default: 'Equilíbrio. Segue o claro ou escuro do Windows.',
  gamer: 'Sempre escuro e mais vibrante. Abas paradas dormem em 5 minutos, a RAM fica limitada a 1,5 GB e vale o limite de rede.',
  clean: 'Visual mínimo e sem barra de favoritos. O escudo continua ligado.',
  work: 'Abas verticais e cores discretas.',
};
const REDE_MBPS = [1, 2, 5, 10, 20, 50];
$('rede').append(new Option('sem limite', '0'), ...REDE_MBPS.map((v) => new Option(`${v} Mbps`, String(v))));
$('rede').onchange = async () => { const r = await ask('modo', { rede: Number($('rede').value) }); drawMode(r.modo, r.rede); };

function drawMode(modo, rede) {
  if (rede !== undefined) $('rede').value = String(rede);
  for (const b of document.querySelectorAll('[data-modo]')) b.setAttribute('aria-pressed', String(b.dataset.modo === modo));
  $('modo-nota').textContent = NOTAS[modo] ?? '';
}
for (const b of document.querySelectorAll('[data-modo]')) {
  b.onclick = async () => { drawMode(b.dataset.modo); const r = await ask('modo', { nome: b.dataset.modo }); drawMode(r.modo, r.rede); };
}

function draw(s) {
  drawMode(s.modo, s.rede);
  $('autojogo').checked = s.settings.autoGame;
  $('cpu').value = s.settings.cpuLimitPct ?? '';
  if (document.activeElement !== $('acordados')) $('acordados').value = s.settings.keepAwake.join(', ');
  $('jogo-estado').textContent = s.inGame ? 'Jogo aberto: o Fyro recuou (abas dormindo, downloads em espera, limite de rede, CPU e prioridade baixa).'
    : s.gameOpen ? 'Jogo aberto.' : '';
  const r = s.report;
  $('relatorio').textContent = r.games
    ? `Nos jogos: ${r.games} partidas, ${r.gameMinutes ?? 0} min, ${r.tabsSlept ?? 0} abas dormindo, ${(r.freedMb ?? 0).toLocaleString('pt-BR')} MB liberados, ${r.downloadsPaused ?? 0} downloads em espera.`
    : '';
  $('total').textContent = `${s.totalMb.toLocaleString('pt-BR')} MB`;
  $('sleep').value = s.settings.sleepAfterMinutes ?? '';
  $('limit').value = s.settings.ramLimitMb ?? '';
  $('lowend').checked = s.settings.lowEndMode;
  $('liberada').textContent = s.freedMb.toLocaleString('pt-BR');
  $('golpes').textContent = s.scamCount.toLocaleString('pt-BR');
  $('abas').replaceChildren(...s.tabs.sort((a, b) => (b.mb ?? 0) - (a.mb ?? 0)).map((t) => {
    const li = document.createElement('li');
    li.className = t.active ? 'ativa' : t.sleeping ? 'dormindo' : '';
    const name = document.createElement('span');
    name.textContent = t.title || '(sem título)';
    const mem = document.createElement('span');
    mem.textContent = t.sleeping ? '💤' : t.mb === null ? '-' : `${t.mb} MB`;
    li.append(name, mem);
    li.onclick = () => { void chrome.tabs.update(t.id, { active: true }); void chrome.windows.update(t.windowId, { focused: true }); };
    return li;
  }));
}
const refresh = async () => draw(await ask('estado'));
const number = (v) => (v === '' ? null : Number(v));
const save = async () => draw(await ask('preferencias', {
  settings: { sleepAfterMinutes: number($('sleep').value), ramLimitMb: number($('limit').value), lowEndMode: $('lowend').checked,
    autoGame: $('autojogo').checked, keepAwake: $('acordados').value, cpuLimitPct: number($('cpu').value) },
}));
for (const id of ['sleep', 'limit', 'lowend', 'autojogo', 'acordados', 'cpu']) $(id).onchange = save;
$('ping').onclick = async () => {
  $('ping-valor').textContent = 'medindo...';
  const ms = await ask('ping');
  $('ping-valor').textContent = ms === null ? 'sem conexão' : `${ms} ms`;
};
$('pesada').onclick = async () => { await ask('pesada'); await refresh(); };
$('agora').onclick = async () => { await ask('conferir'); await refresh(); };
void refresh();
setInterval(() => void refresh(), 2000);
