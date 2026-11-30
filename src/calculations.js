// Pure business functions: no DOM, network, clock, or application singleton.
export function normalizeUnit(unit) {
  const value = String(unit ?? '').trim();
  if (value === 'u' || value === 'unit') return 'unit';
  return value;
}

export function toCents(value) {
  const number = Number(value);
  return Math.sign(number) * Math.round((Math.abs(number) + Number.EPSILON) * 100);
}

export function sumMoney(values) {
  return values.reduce((sum, value) => sum + toCents(value), 0) / 100;
}

export function getFilterChoices(data) {
  const tickets = data?.tickets_history ?? [];
  const items = tickets.flatMap(ticket => ticket.items);
  const unique = values => [...new Set(values)].sort((a, b) => a.localeCompare(b, 'fr'));
  return {
    store: unique(tickets.map(ticket => ticket.store_brand)),
    month: unique(tickets.map(ticket => ticket.date.slice(0, 7))),
    category: unique(items.map(item => item.category)),
    tier: unique(items.map(item => item.tier)),
  };
}

/** Whole-ticket filters keep declared totals. Category/tier filters use active lines.
 * Cancellation amounts remain part of declared totals, exactly as supplied by Drive.
 */
export function selectData(data, filters) {
  const filteredTickets = [];
  const activeItems = [];
  const wholeTickets = filters.category === 'ALL' && filters.tier === 'ALL';
  const basis = !data ? '' : wholeTickets
    ? 'Montants déclarés des tickets. Le brut et les déductions peuvent inclure des annulations ; celles-ci sont exclues des graphiques par produit et du comparateur.'
    : 'Montants des lignes actives correspondant aux catégories et gammes sélectionnées. Les lignes annulées sont exclues des montants.';
  for (const ticket of data?.tickets_history ?? []) {
    if (filters.store !== 'ALL' && ticket.store_brand !== filters.store) continue;
    if (filters.month !== 'ALL' && !ticket.date.startsWith(filters.month)) continue;
    const lines = ticket.items.filter(item =>
      (filters.category === 'ALL' || item.category === filters.category) &&
      (filters.tier === 'ALL' || item.tier === filters.tier));
    if (!lines.length) continue;
    const validLines = lines.filter(item => !item.is_voided);
    activeItems.push(...validLines.map(item => ({
      ...item, ticket_id: ticket.ticket_id, date: ticket.date,
      store_brand: ticket.store_brand, store_city: ticket.store_city,
    })));
    filteredTickets.push({
      ...ticket, filtered_items: lines,
      filtered_gross: wholeTickets ? ticket.gross_total : sumMoney(validLines.map(item => item.gross_amount)),
      filtered_discount: wholeTickets ? ticket.discount_total : sumMoney(validLines.map(item => item.discount_amount)),
      filtered_net: wholeTickets ? ticket.net_paid : sumMoney(validLines.map(item => item.net_amount)),
      filtered_cashback: wholeTickets ? ticket.loyalty_cashback : sumMoney(validLines.map(item => item.loyalty_amount)),
    });
  }
  return { filteredTickets, activeItems, basis };
}

export function computeDashboard(tickets) {
  const totalTickets = tickets.length;
  const totalGross = sumMoney(tickets.map(ticket => ticket.filtered_gross));
  const totalDiscount = sumMoney(tickets.map(ticket => ticket.filtered_discount));
  const totalNet = sumMoney(tickets.map(ticket => ticket.filtered_net));
  const totalCashback = sumMoney(tickets.map(ticket => ticket.filtered_cashback));
  return {
    totalTickets, totalGross, totalDiscount, totalNet, totalCashback,
    realNetCost: sumMoney([totalNet, -totalCashback]),
    totalSaved: sumMoney([totalDiscount, totalCashback]),
    discountRate: totalGross > 0 ? totalDiscount / totalGross * 100 : 0,
    avgGross: totalTickets ? totalGross / totalTickets : 0,
    avgNet: totalTickets ? totalNet / totalTickets : 0,
  };
}

export function computeUnitPriceForMode(item, mode) {
  if (mode === 'gross') return item.gross_amount / item.norm_qty;
  if (mode === 'effective') return Math.max(0, sumMoney([item.net_amount, -item.loyalty_amount])) / item.norm_qty;
  return item.normalized_unit_price_ttc;
}

/** Historical line-level observations. Promotions are NOT averaged across a basket.
 * Same product with different units is intentionally split, never directly compared.
 */
export function buildComparison(data, activeItems, { search = '', unit = 'ALL', onlyMulti = false, mode = 'net' } = {}) {
  const catalog = new Map((data?.products_catalog ?? []).map(product => [product.canonical_id, product]));
  const grouped = new Map();
  const query = search.toLowerCase().trim();
  for (const item of activeItems) {
    if (unit !== 'ALL' && normalizeUnit(item.unit) !== normalizeUnit(unit)) continue;
    if (item.is_voided || !(item.norm_qty > 0)) continue;
    const cid = item.canonical_id;
    const itemUnit = normalizeUnit(item.unit);
    const key = JSON.stringify([cid, itemUnit]);
    if (!grouped.has(key)) {
      const product = catalog.get(cid);
      grouped.set(key, {
        canonical_id: cid, group_id: product?.group_id ?? 'GRP_MISC',
        canonical_name: item.canonical_name, category: item.category,
        tier: item.tier, unit: itemUnit, observations: [],
      });
    }
    grouped.get(key).observations.push({
      ticket_id: item.ticket_id, date: item.date, store_brand: item.store_brand,
      store_city: item.store_city, raw_label: item.raw_label,
      unit_price: Number(computeUnitPriceForMode(item, mode).toFixed(3)),
    });
  }
  return [...grouped.values()].map(product => {
    product.observations.sort((a, b) => a.unit_price - b.unit_price);
    const minPrice = product.observations[0].unit_price;
    const maxPrice = product.observations.at(-1).unit_price;
    return {
      ...product, minPrice, maxPrice,
      spreadPct: minPrice > 0 ? (maxPrice - minPrice) / minPrice * 100 : 0,
      distinctStores: new Set(product.observations.map(observation => observation.store_brand)).size,
    };
  }).filter(product => (!onlyMulti || product.observations.length > 1) && (!query ||
    [product.canonical_name, product.canonical_id, product.group_id].some(value => String(value).toLowerCase().includes(query)) ||
    product.observations.some(observation => [observation.store_brand, observation.raw_label].some(value => String(value).toLowerCase().includes(query)))))
    .sort((a, b) => b.spreadPct - a.spreadPct || b.observations.length - a.observations.length);
}

// Charts and summary tables must use the same cent-based aggregation.
export function groupMoney(rows, key, amount, fallback = '') {
  const groups = new Map();
  for (const row of rows) {
    const name = row[key] || fallback;
    groups.set(name, sumMoney([groups.get(name) ?? 0, row[amount]]));
  }
  return [...groups].sort((a, b) => b[1] - a[1]);
}

export function summarizeStores(tickets) {
  const stores = new Map();
  const amounts = ['gross', 'discount', 'net', 'cashback'];
  for (const ticket of tickets) {
    const name = ticket.store_brand;
    if (!stores.has(name)) stores.set(name, { store: name, tickets: 0, lines: 0, gross: 0, discount: 0, net: 0, cashback: 0 });
    const row = stores.get(name);
    row.tickets++;
    row.lines += ticket.filtered_items.filter(item => !item.is_voided).length;
    for (const amount of amounts) row[amount] = sumMoney([row[amount], ticket['filtered_' + amount]]);
  }
  return [...stores.values()].sort((a, b) => b.net - a.net);
}
