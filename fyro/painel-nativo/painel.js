// Painel do Fyro (chrome://fyro e o painel lateral). A lógica roda no navegador.
import { pedir } from './fyro.js';

const $ = (id) => document.getElementById(id);
const BR = (n) => Number(n ?? 0).toLocaleString('pt-BR');
const DENUNCIA = 'https://bizu-denuncias.pressao-mundial-loggi.workers.dev/denuncia';
const DENUNCIA_GITHUB = 'https://github.com/marcaobigz/bizu-golpes-br/issues/new';

function preencher(select, opcoes, rotulo, nada) {
  select.append(new Option(nada, '0'), ...opcoes.map((v) => new Option(rotulo(v), String(v))));
}
preencher($('sleep'), [5, 15, 30, 60], (v) => `${v} minutos`, 'nunca');
preencher($('limit'), [1024, 1536, 2048, 3072, 4096], (v) => `${BR(v / 1024)} GB`, 'sem limite');
preencher($('cpu'), [10, 25, 50], (v) => `até ${v}%`, 'sem limite');
preencher($('rede'), [1, 2, 5, 10, 20, 50], (v) => `${v} Mbps`, 'sem limite');

const NOTAS = {
  default: 'Equilíbrio. Segue o claro ou escuro do Windows.',
  gamer: 'Sempre escuro e mais vibrante. Abas paradas dormem em 5 minutos, a RAM fica limitada a 1,5 GB e vale o limite de rede.',
  clean: 'Visual mínimo e sem barra de favoritos. O escudo continua ligado.',
  work: 'Abas verticais e cores discretas.',
};

function desenharModo(modo, rede) {
  if (rede !== undefined) $('rede').value = String(rede);
  for (const b of document.querySelectorAll('[data-modo]')) b.setAttribute('aria-pressed', String(b.dataset.modo === modo));
  $('modo-nota').textContent = NOTAS[modo] ?? '';
}
for (const b of document.querySelectorAll('[data-modo]')) {
  b.onclick = async () => { desenharModo(b.dataset.modo); const r = await pedir('modo', b.dataset.modo, -1); desenharModo(r.modo, r.rede); };
}
$('rede').onchange = async () => { const r = await pedir('modo', '', Number($('rede').value)); desenharModo(r.modo, r.rede); };

function tamanho(bytes) {
  if (bytes >= 1024 ** 3) return `${BR((bytes / 1024 ** 3).toFixed(1))} GB`;
  if (bytes >= 1024 ** 2) return `${BR(Math.round(bytes / 1024 ** 2))} MB`;
  return `${BR(Math.round(bytes / 1024))} KB`;
}
function duracao(segundos) {
  if (segundos >= 3600) return `${BR((segundos / 3600).toFixed(1))} h`;
  if (segundos >= 60) return `${BR(Math.round(segundos / 60))} min`;
  return `${BR(segundos)} s`;
}
let economia = {};
// 10 Mbit/s = 1,25 MB por segundo (uma conexão 4G comum no Brasil).
const segundosPoupados = (bytes) => Math.round(bytes / (1.25 * 1024 * 1024));

function desenhar(s) {
  $('versao').hidden = !s.versaoNova;
  $('versao').textContent = 'Nova versão do Fyro pronta: feche e abra o navegador para usar.';
  desenharModo(s.modo, s.rede);
  const c = s.config;
  $('autojogo').checked = c.jogoAuto;
  $('cpu').value = String(c.cpu);
  $('sleep').value = String(c.dormir);
  $('limit').value = String(c.limite);
  $('lowend').checked = c.pcFraco;
  if (document.activeElement !== $('acordados')) $('acordados').value = c.acordados.join(', ');
  $('jogo-estado').textContent = s.emJogo ? 'Jogo aberto: o Fyro recuou (abas dormindo, downloads em espera, limite de rede, CPU e prioridade baixa).'
    : s.jogoAberto ? 'Jogo aberto.' : '';
  const r = s.relatorio;
  $('relatorio').textContent = r.partidas
    ? `Nos jogos: ${BR(r.partidas)} partidas, ${BR(r.minutos)} min, ${BR(r.abas)} abas dormindo, ${BR(r.ram_mb)} MB liberados, ${BR(r.downloads)} downloads em espera.`
    : '';
  $('total').textContent = `${BR(s.totalMb)} MB`;
  economia = s.economia;
  $('desde').textContent = economia.desde ? `Desde ${new Date(economia.desde * 1000).toLocaleDateString('pt-BR')}` : '';
  $('e-bloqueados').textContent = BR(economia.bloqueados);
  $('e-dados').textContent = tamanho(economia.bytes ?? 0);
  $('e-tempo').textContent = duracao(segundosPoupados(economia.bytes ?? 0));
  $('e-ram').textContent = `${BR(economia.ram_mb)} MB`;
  $('golpes').textContent = BR(s.golpes);
  $('abas').replaceChildren(...s.abas.sort((a, b) => b.mb - a.mb).map((t) => {
    const li = document.createElement('li');
    li.className = t.ativa ? 'ativa' : t.dormindo ? 'dormindo' : '';
    const nome = document.createElement('span');
    nome.textContent = t.titulo || '(sem título)';
    const mem = document.createElement('span');
    mem.textContent = t.dormindo ? '💤' : t.mb < 0 ? '-' : `${BR(t.mb)} MB`;
    li.append(nome, mem);
    li.onclick = () => void pedir('abrirAba', t.id);
    return li;
  }));
}

function desenharEscudo(e) {
  const botao = $('escudo-botao');
  if (!e.pronto) { $('escudo-texto').textContent = 'Carregando as listas...'; botao.hidden = true; return; }
  if (!e.site) { $('escudo-texto').textContent = 'Ligado em todos os sites.'; botao.hidden = true; return; }
  botao.hidden = false;
  if (e.desligado) {
    $('escudo-texto').textContent = `Desligado em ${e.site} até fechar o Fyro.`;
    botao.textContent = 'Ligar';
  } else {
    $('escudo-texto').textContent = `${BR(e.bloqueados)} bloqueados em ${e.site}.`;
    botao.textContent = 'Desligar neste site';
  }
}
$('escudo-botao').onclick = async () => desenharEscudo(await pedir('alternarEscudo'));

const atualizar = async () => {
  desenhar(await pedir('estado'));
  desenharEscudo(await pedir('escudo'));
};
const salvar = async () => desenhar(await pedir('preferencias', {
  dormir: Number($('sleep').value), limite: Number($('limit').value), cpu: Number($('cpu').value),
  pcFraco: $('lowend').checked, jogoAuto: $('autojogo').checked, acordados: $('acordados').value,
}));
for (const id of ['sleep', 'limit', 'lowend', 'autojogo', 'acordados', 'cpu']) $(id).onchange = salvar;

$('ping').onclick = async () => {
  $('ping-valor').textContent = 'medindo...';
  const tempos = [];
  for (let i = 0; i < 3; i++) {
    const t = performance.now();
    try { await fetch(`https://cloudflare.com/cdn-cgi/trace?${Math.random()}`, { cache: 'no-store' }); } catch { $('ping-valor').textContent = 'sem conexão'; return; }
    tempos.push(performance.now() - t);
  }
  $('ping-valor').textContent = `${Math.round(Math.min(...tempos))} ms`;
};
$('pesada').onclick = async () => { await pedir('pesada'); await atualizar(); };
$('agora').onclick = async () => { await pedir('conferir'); await atualizar(); };
$('zerar').onclick = async () => { await pedir('zerarEconomia'); await atualizar(); };
$('copiar').onclick = async () => {
  const texto = `Com o Fyro Browser eu já bloqueei ${BR(economia.bloqueados)} anúncios e rastreadores, `
    + `deixei de baixar ${tamanho(economia.bytes ?? 0)} e liberei ${BR(economia.ram_mb)} MB de RAM.`;
  await navigator.clipboard.writeText(texto);
  $('copiar').textContent = 'Copiado!';
  setTimeout(() => { $('copiar').textContent = 'Copiar para compartilhar'; }, 2000);
};

// Denúncia anônima: vai só o domínio da aba aberta e o que a pessoa escolheu.
let siteDenunciado = '';
$('denunciar').onclick = async () => {
  const aberto = $('denuncia').hidden;
  $('denuncia').hidden = !aberto;
  $('denunciar').setAttribute('aria-expanded', String(aberto));
  if (!aberto) return;
  siteDenunciado = await pedir('abaAtual');
  $('d-site').textContent = siteDenunciado || '(abra o site que você quer denunciar)';
  $('d-status').textContent = '';
};
$('denuncia').onsubmit = async (e) => {
  e.preventDefault();
  if (!siteDenunciado) { $('d-status').textContent = 'Abra o site que você quer denunciar e tente de novo.'; return; }
  $('d-status').textContent = 'Enviando...';
  try {
    const r = await fetch(DENUNCIA, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ endereco: siteDenunciado, tipo: $('d-tipo').value, canal: $('d-canal').value, descricao: $('d-texto').value.trim().slice(0, 1000) }),
      signal: AbortSignal.timeout(15000),
    });
    const resposta = await r.json().catch(() => ({}));
    $('d-status').textContent = typeof resposta.mensagem === 'string' ? resposta.mensagem.slice(0, 200) : (r.ok ? 'Denúncia enviada. Obrigado!' : `Erro ${r.status}.`);
    if (r.ok) $('d-texto').value = '';
  } catch {
    $('d-status').textContent = 'Sem conexão com o servidor de denúncias. Tente de novo mais tarde.';
  }
};
$('d-github').onclick = (e) => {
  e.preventDefault();
  const site = (siteDenunciado || '').replace(/\./g, '[.]');
  const q = new URLSearchParams({ template: 'denunciar-golpe.yml', title: `[golpe] ${site}`, endereco: site });
  void pedir('abrir', `${DENUNCIA_GITHUB}?${q}`);
};

void atualizar();
setInterval(() => { if (!document.hidden) void atualizar(); }, 2000);
