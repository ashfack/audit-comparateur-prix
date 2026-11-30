import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createDriveClient } from '../src/data.js';
const raw = JSON.parse(await readFile(new URL('./fixtures/master.json', import.meta.url)));
const response = () => ({ ok: true, json: async () => structuredClone(raw) });

test('fetches only Apps Script, with cache busting and one request at a time', async () => {
  let calls = 0, complete;
  const client = createDriveClient({ url: 'https://example.test/exec?existing=1', now: () => 123,
    fetchImpl: (url, options) => {
      calls++;
      assert.equal(url, 'https://example.test/exec?existing=1&t=123');
      assert.equal(options.cache, 'no-store');
      return new Promise(resolve => { complete = resolve; });
    },
  });
  const first = client.load();
  const second = client.load();
  assert.equal(first, second);
  assert.equal(calls, 1);
  complete(response());
  assert.equal((await first).data.tickets_history.length, 2);
});

test('HTTP, JSON, Apps Script, schema and network errors reject cleanly', async () => {
  for (const fetchImpl of [
    async () => ({ ok: false, status: 403 }),
    async () => ({ ok: true, json: async () => { throw new Error('HTML login'); } }),
    async () => ({ ok: true, json: async () => ({ error: 'Accès refusé' }) }),
    async () => ({ ok: true, json: async () => ({ tickets_history: 'invalid' }) }),
    async () => { throw new Error('Réseau indisponible'); },
  ]) {
    const client = createDriveClient({ url: 'https://example.test/exec', fetchImpl });
    await assert.rejects(client.load());
  }
});

test('timeout covers a stalled response body and a later retry succeeds', async () => {
  let triggerTimeout, aborted = false, calls = 0;
  const timers = { setTimeout: callback => { triggerTimeout = callback; return 1; }, clearTimeout() {} };
  const client = createDriveClient({ url: 'https://example.test/exec', timers, fetchImpl: async (_, options) => {
    calls++;
    options.signal.addEventListener('abort', () => { aborted = true; });
    return calls === 1 ? { ok: true, json: () => new Promise(() => {}) } : response();
  } });
  const pending = client.load();
  await Promise.resolve(); // Headers have arrived; JSON body remains pending.
  triggerTimeout();
  await assert.rejects(pending, /Délai/);
  assert.equal(aborted, true);
  assert.equal((await client.load()).data.tickets_history.length, 2);
});
