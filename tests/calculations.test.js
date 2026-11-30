import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { normalizeMasterData } from '../src/data.js';
import { selectData, computeDashboard, buildComparison, computeUnitPriceForMode, getFilterChoices, sumMoney } from '../src/calculations.js';
import { DEFAULT_FILTERS, createState, synchronizeFilters } from '../src/state.js';
import { createCsv } from '../src/exports.js';
const raw = JSON.parse(await readFile(new URL('./fixtures/master.json', import.meta.url)));
const { data } = normalizeMasterData(raw);

test('money is summed in cents, including negative adjustments', () => {
  assert.equal(sumMoney([0.1, 0.2]), 0.3);
  assert.equal(sumMoney([3.49, -3.49]), 0);
  assert.equal(sumMoney(Array(1000).fill(0.01)), 10);
  assert.equal(sumMoney([-1.005]), -1.01);
});

test('whole scope matches declared amounts and excludes voided lines from observations', () => {
  const selected = selectData(data, DEFAULT_FILTERS);
  assert.equal(selected.activeItems.length, 3);
  const totals = computeDashboard(selected.filteredTickets);
  assert.equal(totals.totalGross, 43.27);
  assert.equal(totals.totalDiscount, 13.44);
  assert.equal(totals.totalNet, 29.83);
  assert.equal(totals.realNetCost, 28.83);
});

test('store/month filters preserve the declared cancellation convention', () => {
  for (const change of [{ store: 'Magasin B' }, { month: '2027-01' }]) {
    const selected = selectData(data, { ...DEFAULT_FILTERS, ...change });
    assert.equal(selected.filteredTickets.length, 1);
    assert.equal(selected.filteredTickets[0].filtered_gross, 6.67);
    assert.equal(selected.filteredTickets[0].filtered_discount, 4.29);
    assert.equal(selected.filteredTickets[0].filtered_net, 2.38);
  }
});

test('category filters calculate active lines and explain the different basis', () => {
  const selected = selectData(data, { ...DEFAULT_FILTERS, category: 'Épicerie' });
  assert.equal(selected.filteredTickets[0].filtered_gross, 3.18);
  assert.equal(selected.filteredTickets[0].filtered_discount, 0.8);
  assert.equal(selected.filteredTickets[0].filtered_net, 2.38);
  assert.match(selected.basis, /lignes actives/);
});

test('unit filter accepts both u and unit; kg and L keep their own observations', () => {
  const items = selectData(data, DEFAULT_FILTERS).activeItems;
  const item = { ...items[0], canonical_id: 'FRUIT', unit: 'u', norm_qty: 1 };
  for (const unit of ['unit', 'u']) {
    assert.equal(buildComparison(data, [item], { unit }).length, 1);
    assert.equal(buildComparison(data, [{ ...item, unit: 'unit' }], { unit }).length, 1);
  }
  assert.equal(buildComparison(data, items, { unit: 'kg' })[0].observations.length, 2);
  assert.equal(buildComparison(data, items, { unit: 'L' })[0].observations.length, 1);
});

test('comparison preserves promotion observations without calling them distinct stores', () => {
  const items = selectData(data, DEFAULT_FILTERS).activeItems;
  const products = buildComparison(data, items, { onlyMulti: true });
  assert.equal(products.length, 1);
  assert.equal(products[0].distinctStores, 1);
  assert.equal(products[0].minPrice, 6.583);
  assert.equal(products[0].maxPrice, 13.25);
});

test('comparison does not mix units or lose products with special object keys', () => {
  const item = selectData(data, DEFAULT_FILTERS).activeItems[0];
  const products = buildComparison(data, [
    { ...item, canonical_id: '__proto__', unit: 'kg' },
    { ...item, canonical_id: '__proto__', unit: 'L' },
  ]);
  assert.equal(products.length, 2);
});

test('gross, net and loyalty modes use the normalized quantity', () => {
  const item = data.tickets_history[0].items[0];
  assert.equal(computeUnitPriceForMode(item, 'gross'), 36.6 / 32);
  assert.equal(computeUnitPriceForMode(item, 'effective'), 26.45 / 32);
  assert.equal(computeUnitPriceForMode(item, 'net'), 0.8578);
});

test('months are discovered from data and removed filters reset in state', () => {
  const choices = getFilterChoices(data);
  assert.deepEqual(choices.month, ['2026-08', '2027-01']);
  const state = createState();
  state.filters.store = 'disparu';
  state.filters.month = '2027-01';
  synchronizeFilters(state, choices);
  assert.equal(state.filters.store, 'ALL');
  assert.equal(state.filters.month, '2027-01');
});

test('CSV quotes labels and neutralizes formula strings', () => {
  const csv = createCsv([{ raw_label: '=HYPERLINK("example")', net_amount: -1.5 }]);
  assert(csv.startsWith('\uFEFFticket_id;'));
  assert(csv.includes('"\'=HYPERLINK(""example"")"'));
  assert(csv.includes('"-1.5"'));
});

test('chart aggregation keeps cent accuracy, sorting and special labels', async () => {
  const { groupMoney } = await import('../src/calculations.js');
  assert.deepEqual(groupMoney([
    { category: '__proto__', net: 0.1 }, { category: '__proto__', net: 0.2 },
    { category: '', net: 1 },
  ], 'category', 'net', 'Autre'), [['Autre', 1], ['__proto__', 0.3]]);
});

test('store chart and summary use the same totals and exclude voided line counts', async () => {
  const { summarizeStores } = await import('../src/calculations.js');
  const { filteredTickets } = selectData(data, DEFAULT_FILTERS);
  const stores = summarizeStores(filteredTickets);
  assert.equal(stores.length, 2);
  assert.deepEqual(stores.find(store => store.store === 'Magasin B'), {
    store: 'Magasin B', tickets: 1, lines: 2, gross: 6.67, discount: 4.29, net: 2.38, cashback: 0,
  });
  assert.equal(sumMoney(stores.map(store => store.net)), computeDashboard(filteredTickets).totalNet);
});
