const site = new URLSearchParams(location.search).get('site') ?? '';
document.getElementById('site').textContent = site;
document.getElementById('voltar').onclick = () => location.replace('about:blank');
document.getElementById('abrir').onclick = async () => {
  const r = await chrome.runtime.sendMessage({ tipo: 'liberarGolpe', domain: site });
  if (r?.ok && r.value) location.replace(`http://${site}/`);
};
