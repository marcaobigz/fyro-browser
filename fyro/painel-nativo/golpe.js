// Tela de aviso de golpe (chrome://fyro/golpe?site=...).
import { pedir } from './fyro.js';

const site = new URLSearchParams(location.search).get('site') ?? '';
document.getElementById('site').textContent = site;
document.getElementById('voltar').onclick = () => {
  if (history.length > 1) history.back(); else location.replace('chrome://newtab');
};
document.getElementById('engano').onclick = () => {
  const q = new URLSearchParams({ template: 'remover-site.yml', title: `[engano] ${site}` });
  location.href = `https://github.com/marcaobigz/bizu-golpes-br/issues/new?${q}`;
};
document.getElementById('abrir').onclick = async () => {
  if (await pedir('liberarGolpe', site)) location.replace(`https://${site}/`);
};
