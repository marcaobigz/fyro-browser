// Conversa com o navegador: chrome.send manda, cr.webUIResponse devolve.
const pendentes = new Map();
let seq = 0;
window.cr = {
  webUIResponse(id, ok, valor) {
    const p = pendentes.get(id);
    pendentes.delete(id);
    if (p) (ok ? p.ok : p.erro)(valor);
  },
  webUIListenerCallback() {},
};
export function pedir(mensagem, ...args) {
  return new Promise((ok, erro) => {
    const id = `fyro${++seq}`;
    pendentes.set(id, { ok, erro });
    chrome.send(mensagem, [id, ...args]);
  });
}
// Para os testes automáticos (testes/testar*.py).
window.fyroPedir = pedir;
