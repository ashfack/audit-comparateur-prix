import test from 'node:test';
import assert from 'node:assert/strict';
import { column, tableHead, tableRows, amountColumns } from '../src/views/components.js';
import { fmtEur, matchesSearch } from '../src/format.js';

test('table labels and plain cell values are escaped without losing column alignment', () => {
  const columns = [column('<Produit>', 'name'), column('Quantité', 'qty', { align: 'right' })];
  const header = tableHead(columns);
  const body = tableRows([{ name: '<img src=x onerror=alert(1)>', qty: 2 }], columns);
  assert(header.includes('&lt;Produit&gt;'));
  assert(body.includes('&lt;img'));
  assert(!body.includes('<img'));
  assert.equal((header.match(/<th /g) ?? []).length, 2);
  assert.equal((body.match(/<td /g) ?? []).length, 2);
  assert(header.includes('text-right'));
  assert(body.includes('text-right'));
});

test('empty table keeps the complete column span and escapes its message', () => {
  const columns = [column('A', 'a'), column('B', 'b'), column('C', 'c')];
  const html = tableRows([], columns, { empty: '<aucun achat>' });
  assert(html.includes('colspan="3"'));
  assert(html.includes('&lt;aucun achat&gt;'));
});

test('shared monetary cells preserve discount and optional loyalty prefixes', () => {
  const fields = { gross: 'g', discount: 'd', net: 'n', cashback: 'c' };
  const row = { g: 10, d: 2, n: 8, c: 1.5 };
  const store = tableRows([row], amountColumns(fields));
  const ticket = tableRows([row], amountColumns(fields, { cashbackPrefix: '+' }));
  assert(store.includes('-' + fmtEur(2)));
  assert(store.includes(fmtEur(8)));
  assert(!store.includes('+' + fmtEur(1.5)));
  assert(ticket.includes('+' + fmtEur(1.5)));
});

test('shared search preserves case-insensitive substrings and original accent handling', () => {
  assert(matchesSearch('  LAIT ', ['Lait entier', null]));
  assert(matchesSearch('cré', ['Crémerie']));
  assert(!matchesSearch('cre', ['Crémerie']));
  assert(matchesSearch('', []));
  assert(matchesSearch('2026', ['2026-08-12']));
});
