// Memória por aba, pela API de processos do Chromium.
const MB = 1024 * 1024;

/**
 * processes: resposta de chrome.processes.getProcessInfo([], true).
 * Se um processo atende várias abas, a memória dele é dividida entre elas.
 */
export function memoryFromProcesses(processes) {
  const byTab = {};
  let total = 0;
  for (const p of Object.values(processes)) {
    const bytes = p.privateMemory ?? 0;
    total += bytes;
    const tabIds = [...new Set((p.tasks ?? []).map((t) => t.tabId).filter((id) => id !== undefined && id >= 0))];
    for (const id of tabIds) byTab[id] = (byTab[id] ?? 0) + bytes / tabIds.length / MB;
  }
  for (const id of Object.keys(byTab)) byTab[id] = Math.round(byTab[id]);
  return { byTab, totalMb: Math.round(total / MB) };
}
