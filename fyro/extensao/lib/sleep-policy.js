// Decide quais abas devem dormir. Portado de src/main/memory/sleep-policy.ts do Bizu.
export const LIMIT_GRACE_MINUTES = 2;

export function pickTabsToSleep(tabs, rules, now) {
  const canSleep = tabs.filter((t) => !t.active && !t.sleeping && !t.audible && !t.keepAwake);
  const chosen = new Set();

  // 1) Por tempo: abas paradas há mais de X minutos.
  if (rules.sleepAfterMinutes !== null) {
    const idleMs = rules.sleepAfterMinutes * 60_000;
    for (const tab of canSleep) if (now - tab.lastActiveAt >= idleMs) chosen.add(tab.id);
  }

  // 2) Por limite de RAM: adormece as usadas há mais tempo até caber no limite.
  if (rules.ramLimitMb !== null) {
    let total = rules.totalMb;
    for (const tab of canSleep) if (chosen.has(tab.id)) total -= tab.memoryMb ?? 0;
    const graceMs = LIMIT_GRACE_MINUTES * 60_000;
    const oldestFirst = canSleep
      .filter((t) => !chosen.has(t.id) && now - t.lastActiveAt >= graceMs)
      .sort((a, b) => a.lastActiveAt - b.lastActiveAt);
    for (const tab of oldestFirst) {
      if (total <= rules.ramLimitMb) break;
      chosen.add(tab.id);
      total -= tab.memoryMb ?? 0;
    }
  }
  return tabs.filter((t) => chosen.has(t.id)).map((t) => t.id);
}
