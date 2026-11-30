// Optional real-browser check. No live call is made to Apps Script: its HTTP
// response is substituted at the transport boundary, without adding import to the app.
import assert from 'node:assert/strict';
import { readFile, mkdir } from 'node:fs/promises';
import { createServer } from 'node:http';
import { buildHtml } from '../build.mjs';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const raw = JSON.parse(await readFile(process.argv[2] || new URL('./fixtures/master.json', import.meta.url), 'utf8'));
const html = await buildHtml();
const server = createServer((request, response) => {
  response.setHeader('Content-Type', 'text/html; charset=utf-8');
  response.end(request.url === '/audit.html' ? html
    : '<!DOCTYPE html><html><body style="margin:0"><iframe title="Audit" sandbox="allow-scripts allow-same-origin allow-downloads" style="border:0;width:100%;height:100vh" src="/audit.html"></iframe></body></html>');
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
let browser;
try {
  browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  let calls = 0, fail = false;
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('https://script.google.com/**', async route => {
    calls++;
    await route.fulfill({ status: fail ? 503 : 200, contentType: 'application/json', body: JSON.stringify(raw) });
  });
  await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: 'networkidle' });
  const frame = page.frameLocator('iframe');
  await frame.locator('#sourceStatusBadge').filter({ hasText: /^Drive OK$/ }).waitFor();
  assert.equal(await frame.locator('input[type=file]').count(), 0);
  assert.equal(await frame.locator('#kpiTicketsCount').textContent(), String(raw.tickets_history.length));
  assert.equal(await frame.locator('#driveErrorBanner').isVisible(), false);
  await frame.locator('[data-tab="comparator"]').click();
  await frame.locator('#comparatorUnitFilter').selectOption('unit');
  const expectedUnits = new Set(raw.tickets_history.flatMap(t => t.items).filter(i => !i.is_voided && ['u', 'unit'].includes(i.unit_measure ?? i.unit)).map(i => i.canonical_id));
  const unitRows = await frame.locator('#comparatorTableBody tr').count();
  assert.equal(unitRows, expectedUnits.size || 1); // Empty-state row when fixture contains no active units.
  if (expectedUnits.size) assert(!((await frame.locator('#comparatorTableBody').textContent()).includes('Aucun produit')));
  await frame.locator('[data-tab="tickets"]').click();
  const firstTicket = frame.locator('#ticketsListContainer button[data-ticket-id]').first();
  await firstTicket.click();
  assert.equal(await firstTicket.getAttribute('aria-expanded'), 'true');
  assert((await frame.locator('#ticketsListContainer table').count()) > 0);
  await frame.locator('[data-tab="catalog"]').click();
  assert((await frame.locator('#catalogTableBody tr').count()) > 0);
  await frame.locator('[data-tab="dashboard"]').click();
  // Check exported raw JSON is preserved, not replaced by normalized UI data.
  const downloadEvent = page.waitForEvent('download');
  await frame.locator('#exportJsonBtn').click();
  const download = await downloadEvent;
  const exported = JSON.parse(await readFile(await download.path(), 'utf8'));
  assert.deepEqual(exported, raw);
  await mkdir(new URL('../artifacts/', import.meta.url), { recursive: true });
  await page.screenshot({ path: new URL('../artifacts/desktop.png', import.meta.url).pathname, fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: new URL('../artifacts/mobile.png', import.meta.url).pathname, fullPage: true });
  // A failed refresh must clear previously displayed data, and retry must recover.
  fail = true;
  await frame.locator('#refreshDriveBtn').click();
  await frame.locator('#driveErrorBanner').waitFor({ state: 'visible' });
  assert.equal(await frame.locator('#kpiNetPaid').textContent(), '—');
  assert.equal(await frame.locator('#exportJsonBtn').isDisabled(), true);
  fail = false;
  await frame.locator('#retryDriveBannerBtn').click();
  await frame.locator('#sourceStatusBadge').filter({ hasText: /^Drive OK$/ }).waitFor();
  assert.equal(await frame.locator('#driveErrorBanner').isVisible(), false);
  assert.equal(calls, 3);
  assert.deepEqual(errors, []);
  console.log(`Browser OK: ${raw.tickets_history.length} tickets, ${expectedUnits.size} unit products; tabs, expansion, raw export, mobile, Drive failure/retry.`);
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
