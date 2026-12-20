// Lista contra golpes. Portado de src/main/shield/scam-list.ts do Bizu.
export const SCAM_LIST_URL = 'https://raw.githubusercontent.com/marcaobigz/bizu-golpes-br/main/lista.txt';
/** Sempre bloqueado, mesmo sem internet: serve para testar o aviso. */
export const SCAM_TEST_DOMAIN = 'golpe-teste.invalid';
export const SCAM_LIST_MAX_BYTES = 5 * 1024 * 1024;
/** O navegador aceita no máximo 5000 regras de redirecionamento. */
export const MAX_RULES = 5000;

const RULE = /^\|\|((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9-]{2,})\^$/;

export function parseScamList(text) {
  const domains = new Set([SCAM_TEST_DOMAIN]);
  for (const raw of text.split('\n')) {
    const match = RULE.exec(raw.trim().toLowerCase());
    if (match) domains.add(match[1]);
  }
  return domains;
}

/** Uma regra por domínio (vale para os subdomínios): abre o aviso no lugar do site. */
export function rulesFor(domains) {
  return [...domains].slice(0, MAX_RULES).map((domain, i) => ({
    id: i + 1,
    priority: 10,
    action: { type: 'redirect', redirect: { extensionPath: `/aviso/aviso.html?site=${encodeURIComponent(domain)}` } },
    condition: { requestDomains: [domain], resourceTypes: ['main_frame'] },
  }));
}
