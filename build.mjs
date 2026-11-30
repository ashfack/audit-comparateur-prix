import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import vm from 'node:vm';
import { APP_VERSION } from './src/config.js';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
// Dependency order, explicit and reviewable. No npm dependency, minifier or CDN build.
export const SOURCE_FILES = [
  'config.js', 'state.js', 'format.js', 'calculations.js', 'data.js', 'exports.js', 'ui.js',
  'views/icons.js', 'views/controls.js', 'views/components.js', 'views/charts.js', 'views/dashboard.js', 'views/comparator.js', 'views/tickets.js', 'views/catalog.js', 'app.js',
];

export async function buildHtml() {
  let page = await readFile(path.join(ROOT, 'src/page.html'), 'utf8');
  const styles = await readFile(path.join(ROOT, 'src/styles.css'), 'utf8');
  const sections = [];
  const available = new Set();
  for (const filename of SOURCE_FILES) {
    const source = await readFile(path.join(ROOT, 'src', filename), 'utf8');
    // Deliberately supports named, single-line LOCAL imports only. Fail closed if
    // someone introduces another import form; use a real bundler if that becomes useful.
    const body = source.replace(/^import\s+\{[^\n]+\}\s+from\s+['"]([^'"]+)['"];?\s*$/gm, (_, dependency) => {
      const resolved = path.posix.normalize(path.posix.join(path.posix.dirname(filename), dependency));
      if (!available.has(resolved)) throw new Error(`Dépendance absente ou mal ordonnée : ${filename} → ${dependency}`);
      return '';
    }).replace(/^export\s+(?=(?:async\s+)?(?:function|class|const|let)\b)/gm, '');
    if (/^\s*(import|export)\b/m.test(body)) throw new Error(`Syntaxe de module non prise en charge : ${filename}`);
    sections.push(`// ─── ${filename} ───\n${body.trim()}`);
    available.add(filename);
  }
  const program = `(() => {\n'use strict';\n${sections.join('\n\n')}\n\nif (document.readyState === 'loading') {\n  document.addEventListener('DOMContentLoaded', () => startApp(), { once: true });\n} else {\n  startApp();\n}\n})();`;
  new vm.Script(program, { filename: 'audit-tickets.bundle.js' });
  page = page.replace('{{APP_VERSION}}', APP_VERSION)
    .replace('<!-- APP_STYLES -->', () => `<style>\n${styles}\n</style>`)
    .replace('<!-- APP_SCRIPT -->', () => `<script>\n${program.replace(/<\/script/gi, '<\\/script')}\n</script>`);
  if (/<!-- APP_(?:STYLES|SCRIPT) -->|\{\{APP_VERSION\}\}/.test(page)) throw new Error('Marqueur de génération non résolu.');
  if (/jsonImportInput|FileReader|type=["']file["']/.test(page)) throw new Error('Une fonctionnalité d’import subsiste.');
  return '<!-- FICHIER GÉNÉRÉ : modifier src/, puis exécuter node build.mjs. -->\n' + page;
}

export async function build() {
  const html = await buildHtml();
  await mkdir(path.join(ROOT, 'dist'), { recursive: true });
  const output = path.join(ROOT, 'dist/audit-tickets.html');
  await writeFile(output, html);
  return output;
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  console.log(`HTML Google Sites généré : ${await build()}`);
}
