import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { normalizeMasterData } from '../src/data.js';
const original = JSON.parse(await readFile(new URL('./fixtures/master.json', import.meta.url)));
const fixture = () => structuredClone(original);

test('packs: explicit line volume is not multiplied twice', () => {
  const { data, issues } = normalizeMasterData(fixture());
  assert.equal(data.tickets_history[0].items[0].norm_qty, 32);
  assert.equal(data.tickets_history[0].items[0].gross_amount, 36.6);
  assert.equal(data.tickets_history[0].items[0].normalized_unit_price_ttc, 0.8578);
  assert.deepEqual(issues.map(issue => issue.code), ['VOIDED_INCLUDED']);
});

test('missing line volume: quantity times catalogue pack size', () => {
  const raw = fixture();
  delete raw.tickets_history[0].items[0].weight_or_volume;
  assert.equal(normalizeMasterData(raw).data.tickets_history[0].items[0].norm_qty, 32);
});

test('alternative gross field can derive net without a supplied net', () => {
  const raw = fixture();
  const item = raw.tickets_history[0].items[0];
  delete item.line_total_ttc_after_discount;
  delete item.unit_price_ttc_before_discount;
  item.line_total_ttc_before_discount = 36.6;
  assert.equal(normalizeMasterData(raw).data.tickets_history[0].items[0].net_amount, 27.45);
});

test('decimal strings and explicit false strings are parsed without silent zero/void', () => {
  const raw = fixture();
  const item = raw.tickets_history[0].items[0];
  item.line_total_ttc_after_discount = '27,45';
  item.is_voided = 'false';
  const normalized = normalizeMasterData(raw).data.tickets_history[0].items[0];
  assert.equal(normalized.net_amount, 27.45);
  assert.equal(normalized.is_voided, false);
});

test('invalid values identify the ticket and line', () => {
  for (const change of [
    item => { item.line_total_ttc_after_discount = 'invalide'; },
    item => { item.weight_or_volume = 0; },
    item => { item.is_voided = 'non'; },
    item => { item.unit_measure = 'g'; },
    item => { item.canonical_id = ''; },
  ]) {
    const raw = fixture();
    change(raw.tickets_history[0].items[0]);
    assert.throws(() => normalizeMasterData(raw), /Ticket 1, ligne 1/);
  }
});

test('rejects malformed structures, unknown schemas, duplicate IDs and invalid dates', () => {
  assert.throws(() => normalizeMasterData({}), /tickets_history/);
  for (const mutate of [
    raw => { raw.schema_version = 'other'; },
    raw => { raw.tickets_history[0].date = '2026-02-30'; },
    raw => { raw.tickets_history[1].ticket_id = 1; },
    raw => { raw.tickets_history[0].items = null; },
    raw => { raw.tickets_history[0].items = [null]; },
    raw => { raw.tickets_history[1].items[1].line_number = 1; },
  ]) {
    const raw = fixture(); mutate(raw);
    assert.throws(() => normalizeMasterData(raw));
  }
});

test('reconciliation and supplied unit-price errors are visible without rewriting source amounts', () => {
  const raw = fixture();
  raw.tickets_history[0].total_ttc_paid = 100;
  raw.tickets_history[0].items[0].normalized_unit_price_ttc = 3;
  const { data, issues } = normalizeMasterData(raw);
  assert.equal(data.tickets_history[0].net_paid, 100);
  assert(issues.some(issue => issue.code === 'TICKET_AMOUNT_MISMATCH'));
  assert(issues.some(issue => issue.code === 'TICKET_EQUATION_MISMATCH'));
  assert(issues.some(issue => issue.code === 'UNIT_PRICE_MISMATCH'));
});

test('summary totals are checked and missing catalogue entries are reported', () => {
  const raw = fixture();
  raw.summary_stats = { total_tickets: 999, total_ttc_paid_eur: 999 };
  delete raw.products_catalog.MILK;
  const { issues } = normalizeMasterData(raw);
  for (const code of ['SUMMARY_COUNT_MISMATCH', 'SUMMARY_MISMATCH', 'MISSING_PRODUCT']) {
    assert(issues.some(issue => issue.code === code));
  }
});

test('normalization does not mutate original JSON and normalizes unit aliases', () => {
  const raw = fixture();
  const before = structuredClone(raw);
  const result = normalizeMasterData(raw);
  assert.deepEqual(raw, before);
  assert.equal(result.data.tickets_history[1].items[2].unit, 'unit');
  assert.equal(result.data.alias_mappings[0].mapping_id, 'MILK');
});

test('object catalogue keys supply missing IDs, while duplicate catalogue IDs are rejected', () => {
  const raw = fixture();
  delete raw.products_catalog.MILK.canonical_id;
  assert.equal(normalizeMasterData(raw).data.products_catalog[0].canonical_id, 'MILK');
  raw.products_catalog = [original.products_catalog.MILK, original.products_catalog.MILK];
  assert.throws(() => normalizeMasterData(raw), /canonical_id dupliqué/);
});
