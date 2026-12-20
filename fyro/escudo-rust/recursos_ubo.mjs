// Junta os scriptlets e os arquivos de troca do uBlock Origin (GPLv3, de Raymond Hill) no
// formato de recursos do adblock-rust, mais os recursos extras da Brave.
// Uso: node recursos_ubo.mjs <pasta src do uBO> <recursos-brave.json> <saída.json>
import { readFileSync, writeFileSync } from 'node:fs';
import { join, extname } from 'node:path';
import { pathToFileURL } from 'node:url';

const [src, brave, saida] = process.argv.slice(2);
const b64 = (x) => Buffer.from(x).toString('base64');
const CONFIAVEL = 1; // só as listas do próprio uBO podem usar os scriptlets "trusted-*"

const { builtinScriptlets } = await import(pathToFileURL(join(src, 'js/resources/scriptlets.js')).href);
const recursos = builtinScriptlets.map((s) => ({
  name: s.name,
  aliases: s.aliases ?? [],
  kind: { mime: s.name.endsWith('.fn') ? 'fn/javascript' : 'application/javascript' },
  content: b64(s.fn.toString()),
  dependencies: s.dependencies ?? [],
  permission: s.requiresTrust ? CONFIAVEL : 0,
}));

const MIME = { '.js': 'application/javascript', '.gif': 'image/gif', '.png': 'image/png', '.mp4': 'video/mp4',
  '.mp3': 'audio/mp3', '.html': 'text/html', '.txt': 'text/plain', '.xml': 'text/xml', '.json': 'application/json',
  '.css': 'text/css', '.wav': 'audio/wav' };
const { default: trocas } = await import(pathToFileURL(join(src, 'js/redirect-resources.js')).href);
let semArquivo = 0;
for (const [nome, d] of trocas) {
  const mime = MIME[extname(nome)];
  let conteudo;
  try { conteudo = readFileSync(join(src, 'web_accessible_resources', nome)); } catch { semArquivo++; continue; }
  if (!mime) { semArquivo++; continue; }
  const aliases = d.alias === undefined ? [] : [d.alias].flat();
  recursos.push({ name: nome, aliases, kind: { mime }, content: conteudo.toString('base64') });
}

const nomes = new Set(recursos.flatMap((r) => [r.name, ...r.aliases]));
const extras = JSON.parse(readFileSync(brave, 'utf8')).filter((r) => !nomes.has(r.name));
writeFileSync(saida, JSON.stringify([...recursos, ...extras]));
console.log(`scriptlets: ${builtinScriptlets.length}, trocas: ${trocas.size - semArquivo}, da Brave: ${extras.length}`);
