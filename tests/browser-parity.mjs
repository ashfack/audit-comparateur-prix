// Compare a previously delivered HTML with the current build, using identical
// mocked Drive responses. Baseline HTML and personal JSON remain outside the repo.
import assert from 'node:assert/strict';
import { isDeepStrictEqual } from 'node:util';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { buildHtml } from '../build.mjs';

if (!process.argv[2]) throw new Error('Usage: node tests/browser-parity.mjs ancien.html [master.json]');
const before = await readFile(process.argv[2], 'utf8');
const after = await buildHtml();
const raw = JSON.parse(await readFile(process.argv[3] || new URL('./fixtures/master.json', import.meta.url), 'utf8'));
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const server = createServer((request, response) => {
  response.setHeader('Content-Type', 'text/html; charset=utf-8');
  response.end(request.url === '/before' ? before : after);
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
let browser;
try {
  browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
  async function characterize(url) {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.text().startsWith('[AUDIT_')) errors.push(message.text()); });
    await page.route('https://script.google.com/**', route => route.fulfill({ contentType: 'application/json', body: JSON.stringify(raw) }));
    await page.goto(`http://127.0.0.1:${server.address().port}/${url}`, { waitUntil: 'networkidle' });
    await page.locator('#sourceStatusBadge').filter({ hasText: /^Drive OK$/ }).waitFor();
    const snapshots = [];
    async function capture(name) {
      snapshots.push(await page.evaluate(name => {
        const texts = selector => [...document.querySelectorAll(selector)].map(node => node.textContent.replace(/\s+/g, ' ').trim());
        const chart = id => {
          const instance = Chart.getChart(id);
          const callbacks = instance.config.options.plugins.tooltip.callbacks;
          const sample = { raw: instance.data.datasets[0]?.data[0] ?? 0, dataset: instance.data.datasets[0], dataIndex: 0 };
          return {
            type: instance.config.type, labels: instance.data.labels,
            datasets: instance.data.datasets.map(dataset => ({
              label: dataset.label, data: [...dataset.data], backgroundColor: dataset.backgroundColor,
              borderColor: dataset.borderColor, borderDash: dataset.borderDash, borderRadius: dataset.borderRadius,
              fill: dataset.fill, tension: dataset.tension, pointRadius: dataset.pointRadius, pointBackgroundColor: dataset.pointBackgroundColor,
            })),
            tooltip: callbacks.label?.(sample), title: callbacks.title?.([sample]) ?? null,
          };
        };
        return {
          name, kpis: texts('[id^="kpi"]'), headers: texts('th'),
          storeRows: texts('#storeSummaryBody tr'), comparatorRows: texts('#comparatorTableBody tr'),
          ticketText: texts('#ticketsListContainer'), catalogueRows: texts('#catalogTableBody tr'),
          tierText: texts('#tierBreakdownList'), charts: ['chartCategory', 'chartStore', 'chartTimeline', 'chartTier'].map(chart),
        };
      }, name));
    }
    await capture('initial');
    for (const [id, key] of [['filterStore', 'enseigne'], ['filterMonth', 'date'], ['filterCategory', 'category'], ['filterTier', 'tier']]) {
      const option = await page.locator('#' + id + ' option').nth(1).getAttribute('value');
      await page.selectOption('#' + id, option);
      await capture(key);
      await page.click('#resetFiltersBtn');
    }
    await page.click('[data-tab="comparator"]');
    for (const unit of ['unit', 'kg', 'L']) {
      await page.selectOption('#comparatorUnitFilter', unit);
      await capture(unit);
    }
    await page.selectOption('#comparatorUnitFilter', 'ALL');
    for (const mode of ['Gross', 'Effective', 'Net']) {
      await page.click('#priceMode' + mode + 'Btn');
      await capture(mode);
    }
    await page.check('#onlyMultiCompareCheckbox');
    await capture('multi');
    await page.fill('#comparatorSearchInput', 'lait');
    await capture('search');
    await page.click('[data-tab="tickets"]');
    await page.click('#expandAllTicketsBtn');
    await capture('expanded');
    await page.fill('#ticketSearchInput', raw.tickets_history[0].items[0].raw_label);
    await capture('ticket-search');
    await page.click('[data-tab="catalog"]');
    await page.fill('#catalogSearchInput', 'lait');
    await capture('catalogue');
    assert.deepEqual(errors, []);
    await page.close();
    return snapshots;
  }
  const expected = await characterize('before');
  const actual = await characterize('after');
  assert.equal(actual.length, expected.length);
  for (let index = 0; index < expected.length; index++) {
    for (const key of Object.keys(expected[index])) {
      if (!isDeepStrictEqual(actual[index][key], expected[index][key])) {
        throw new Error(`Parity mismatch: ${expected[index].name}.${key}`);
      }
    }
  }
  console.log(`Parity OK: ${actual.length} scenarios, rendered values, headers, tables, charts and tooltips preserved.`);
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
