import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { APP_VERSION } from '../src/config.js';
import { buildHtml } from '../build.mjs';

test('build is deterministic, parseable, single-file and contains no import UI or local assets', async () => {
  const html = await buildHtml();
  assert.equal(html, await buildHtml());
  assert(!/jsonImportInput|FileReader|type=["']file["']|Importer JSON/.test(html));
  assert(!/\{\{APP_VERSION\}\}|<!-- APP_SCRIPT -->|<!-- APP_STYLES -->/.test(html));
  assert(!/<script\b[^>]*\bsrc=["'](?!https:\/\/)/.test(html));
  const scripts = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)];
  new vm.Script(scripts.at(-1)[1]);
  assert(html.includes(`Application ${APP_VERSION}`));
  assert.match(html, /dataQualityPanel/);
});
