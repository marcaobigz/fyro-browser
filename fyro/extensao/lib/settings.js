// Preferências de memória. Portado de src/main/memory/settings.ts do Bizu.
export const SLEEP_OPTIONS_MINUTES = [5, 15, 30, 60];
export const RAM_LIMIT_OPTIONS_MB = [1024, 1536, 2048, 3072, 4096];
export const CPU_LIMIT_OPTIONS_PCT = [10, 25, 50];
export const LOW_END_SLEEP_MINUTES = 5;
export const LOW_END_RAM_LIMIT_MB = 1536;
export const DEFAULT_SETTINGS = { sleepAfterMinutes: 30, ramLimitMb: null, lowEndMode: false, autoGame: true, keepAwake: [], cpuLimitPct: 25 };

/** Até 50 domínios, só letras, números, ponto e hífen. */
export function normalizeDomains(raw) {
  const list = Array.isArray(raw) ? raw : typeof raw === 'string' ? raw.split(/[\s,;]+/) : [];
  const clean = list.map((d) => String(d).trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '').replace(/^www\./, ''))
    .filter((d) => /^[a-z0-9.-]{1,253}$/.test(d) && d.includes('.'));
  return [...new Set(clean)].slice(0, 50);
}

const pick = (value, allowed, fallback) => (allowed.includes(value) ? value : fallback);

/** Recebe qualquer coisa e devolve preferências válidas. O que estiver errado volta para `base`. */
export function normalizeSettings(raw, base = DEFAULT_SETTINGS) {
  const input = typeof raw === 'object' && raw !== null ? raw : {};
  return {
    sleepAfterMinutes: 'sleepAfterMinutes' in input
      ? pick(input.sleepAfterMinutes, [null, ...SLEEP_OPTIONS_MINUTES], base.sleepAfterMinutes)
      : base.sleepAfterMinutes,
    ramLimitMb: 'ramLimitMb' in input
      ? pick(input.ramLimitMb, [null, ...RAM_LIMIT_OPTIONS_MB], base.ramLimitMb)
      : base.ramLimitMb,
    lowEndMode: typeof input.lowEndMode === 'boolean' ? input.lowEndMode : base.lowEndMode,
    autoGame: typeof input.autoGame === 'boolean' ? input.autoGame : base.autoGame ?? true,
    keepAwake: 'keepAwake' in input ? normalizeDomains(input.keepAwake) : base.keepAwake ?? [],
    cpuLimitPct: 'cpuLimitPct' in input ? pick(input.cpuLimitPct, [null, ...CPU_LIMIT_OPTIONS_PCT], base.cpuLimitPct ?? 25) : base.cpuLimitPct ?? 25,
  };
}

/** O Modo PC fraco aperta as regras: usa o menor valor entre o escolhido e o do modo. */
export function effectiveRules(s) {
  if (!s.lowEndMode) return { sleepAfterMinutes: s.sleepAfterMinutes, ramLimitMb: s.ramLimitMb };
  return {
    sleepAfterMinutes: Math.min(s.sleepAfterMinutes ?? Infinity, LOW_END_SLEEP_MINUTES),
    ramLimitMb: Math.min(s.ramLimitMb ?? Infinity, LOW_END_RAM_LIMIT_MB),
  };
}

/** Até 4,5 GB contamos como PC fraco (parte da memória vai para o vídeo). */
export const isLowEndMachine = (bytes) => bytes > 0 && bytes <= 4.5 * 1024 ** 3;

/** A aba é de um site que nunca dorme? Vale para o domínio e seus subdomínios. */
export function isKeptAwake(url, domains) {
  let host;
  try { host = new URL(url).hostname.toLowerCase(); } catch { return false; }
  return domains.some((d) => host === d || host.endsWith(`.${d}`));
}
