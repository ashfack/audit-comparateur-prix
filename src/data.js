import { CONFIG } from './config.js';
import { normalizeUnit, sumMoney, toCents } from './calculations.js';

export class DataValidationError extends Error {
  constructor(message) { super(message); this.name = 'DataValidationError'; }
}

function dataError(path, message) {
  throw new DataValidationError(`${path} : ${message}`);
}

function readNumber(value, path, fallback) {
  if (value === undefined || value === null || value === '') {
    if (fallback !== undefined) return fallback;
    return dataError(path, 'nombre requis.');
  }
  // Tolerate decimal strings, but never silently turn malformed amounts into zero.
  const parsed = typeof value === 'string'
    ? (/^-?\d+(?:[.,]\d+)?$/.test(value.trim()) ? Number(value.trim().replace(',', '.')) : NaN)
    : value;
  if (typeof parsed !== 'number' || !Number.isFinite(parsed)) dataError(path, 'nombre invalide.');
  return parsed;
}

function readBoolean(value, path) {
  if (value === undefined || value === null) return false;
  if (typeof value === 'boolean') return value;
  if (value === 'true') return true;
  if (value === 'false') return false;
  return dataError(path, 'booléen attendu (true ou false).');
}

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function collectionEntries(value, path) {
  if (value === undefined || value === null) return [];
  if (!isRecord(value) && !Array.isArray(value)) dataError(path, 'objet ou tableau attendu.');
  return Object.entries(value);
}

export function getCatalogLookupMap(data) {
  const result = new Map();
  const rawCatalog = data?.products_catalog;
  for (const [key, product] of collectionEntries(rawCatalog, 'products_catalog')) {
    if (!isRecord(product)) dataError(`products_catalog.${key}`, 'produit invalide.');
    const id = product.canonical_id ?? (Array.isArray(rawCatalog) ? '' : key);
    if (!String(id).trim()) dataError(`products_catalog.${key}`, 'canonical_id requis.');
    if (result.has(String(id))) dataError(`products_catalog.${key}`, 'canonical_id dupliqué.');
    result.set(String(id), product);
  }
  return result;
}

function validDate(value) {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
    && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
}

/** Adapter boundary: preserve the source fields and add one stable internal format.
 * weight_or_volume and norm_qty are LINE totals, never the size of a single pack.
 * See docs/data-contract.md before changing quantity or cancellation rules.
 */
export function normalizeMasterData(payload) {
  if (!isRecord(payload) || !Array.isArray(payload.tickets_history)) {
    dataError('tickets_history', 'tableau requis.');
  }
  const issues = [];
  const issue = (level, code, message) => issues.push({ level, code, message });
  if (payload.schema_version !== CONFIG.supportedSchema) {
    dataError('schema_version', `version attendue : ${CONFIG.supportedSchema}.`);
  }
  const catalogMap = getCatalogLookupMap(payload);
  const ids = new Set();
  const tickets = payload.tickets_history.map((ticket, ti) => {
    const path = `Ticket ${ticket?.ticket_id ?? ti + 1}`;
    if (!isRecord(ticket)) dataError(path, 'objet attendu.');
    if (ticket.ticket_id === undefined || ticket.ticket_id === null || String(ticket.ticket_id).trim() === '') {
      dataError(path, 'ticket_id requis.');
    }
    const ticketId = String(ticket.ticket_id);
    if (ids.has(ticketId)) dataError(path, 'identifiant de ticket dupliqué.');
    ids.add(ticketId);
    if (!validDate(ticket.date)) dataError(path, 'date attendue au format AAAA-MM-JJ, avec une date valide.');
    if (!Array.isArray(ticket.items)) dataError(path, 'items doit être un tableau.');
    const lineIds = new Set();
    const items = ticket.items.map((item, ii) => {
      const lineNo = String(item?.line_no ?? item?.line_number ?? ii + 1);
      const linePath = `${path}, ligne ${lineNo}`;
      if (!isRecord(item)) dataError(linePath, 'objet attendu.');
      if (lineIds.has(lineNo)) dataError(linePath, 'numéro de ligne dupliqué.');
      lineIds.add(lineNo);
      const cid = String(item.canonical_id ?? '').trim();
      if (!cid) dataError(linePath, 'canonical_id requis pour éviter un regroupement de produits inconnus.');
      const product = catalogMap.get(cid);
      if (!product) issue('warning', 'MISSING_PRODUCT', `${linePath} : produit ${cid} absent du catalogue.`);
      const isVoided = readBoolean(item.is_voided, `${linePath}.is_voided`);
      const qty = readNumber(item.qty, `${linePath}.qty`, 1);
      const factorValue = product?.unit_volume_or_weight ?? product?.unit_factor;
      const fallbackQuantity = factorValue === undefined ? qty
        : qty * readNumber(factorValue, `${linePath}.facteur catalogue`);
      const normQty = readNumber(item.norm_qty ?? item.weight_or_volume, `${linePath}.quantité totale`, fallbackQuantity);
      if (normQty <= 0) dataError(linePath, 'la quantité totale doit être strictement positive.');
      const unit = normalizeUnit(item.unit ?? item.unit_measure ?? product?.default_unit ?? product?.standard_unit ?? product?.standard_measure);
      if (!['unit', 'kg', 'L'].includes(unit)) dataError(linePath, `unité non prise en charge : ${unit || '(absente)'}.`);
      const discount = readNumber(item.discount_amount ?? item.discount_amount_ttc, `${linePath}.remise`, 0);
      const grossValue = item.gross_amount ?? item.line_total_ttc_before_discount;
      const netValue = item.net_amount ?? item.line_total_ttc_after_discount;
      const priceValue = item.unit_price_ttc_before_discount;
      const explicitGross = grossValue != null ? readNumber(grossValue, `${linePath}.brut`)
        : priceValue != null ? sumMoney([readNumber(priceValue, `${linePath}.prix brut`) * qty]) : null;
      if (netValue == null && explicitGross === null) dataError(linePath, 'montant net ou montant brut requis.');
      const net = netValue != null ? readNumber(netValue, `${linePath}.net`) : sumMoney([explicitGross, -discount]);
      const gross = explicitGross ?? sumMoney([net, discount]);
      const loyalty = readNumber(item.loyalty_amount ?? item.loyalty_cashback_amount_ttc, `${linePath}.fidélité`, 0);
      const unitPrice = item.normalized_unit_price_ttc == null ? net / normQty
        : readNumber(item.normalized_unit_price_ttc, `${linePath}.prix normalisé`);
      if (!isVoided && Math.abs(unitPrice - net / normQty) > 0.001) {
        issue('warning', 'UNIT_PRICE_MISMATCH', `${linePath} : prix normalisé fourni différent du net divisé par la quantité.`);
      }
      if (Math.abs(toCents(gross) - toCents(discount) - toCents(net)) > 1) {
        issue('warning', 'LINE_AMOUNT_MISMATCH', `${linePath} : brut − remise différent du net.`);
      }
      return {
        ...item, line_no: lineNo, canonical_id: cid,
        raw_label: String(item.raw_label ?? ''),
        canonical_name: String(item.canonical_name ?? product?.canonical_name ?? cid),
        category: String(item.category ?? product?.category ?? 'Non catégorisé'),
        tier: String(item.tier ?? product?.tier ?? 'UNKNOWN'),
        qty, norm_qty: normQty, unit, is_voided: isVoided,
        gross_amount: sumMoney([gross]), discount_amount: sumMoney([discount]),
        net_amount: sumMoney([net]), loyalty_amount: sumMoney([loyalty]),
        normalized_unit_price_ttc: unitPrice,
      };
    });
    const activeLines = items.filter(item => !item.is_voided);
    const allLineTotals = lines => ({
      gross: sumMoney(lines.map(item => item.gross_amount)),
      discount: sumMoney(lines.map(item => item.discount_amount)),
      net: sumMoney(lines.map(item => item.net_amount)),
      cashback: sumMoney(lines.map(item => item.loyalty_amount)),
    });
    const activeTotals = allLineTotals(activeLines);
    const includingVoided = allLineTotals(items);
    const declared = {
      gross: readNumber(ticket.gross_total ?? ticket.total_ttc_before_discounts, `${path}.brut`, activeTotals.gross),
      discount: readNumber(ticket.discount_total ?? ticket.total_discounts_ttc, `${path}.remises`, activeTotals.discount),
      net: readNumber(ticket.net_paid ?? ticket.total_ttc_paid, `${path}.net`, activeTotals.net),
      cashback: readNumber(ticket.loyalty_cashback ?? ticket.total_loyalty_cashback_ttc, `${path}.fidélité`, activeTotals.cashback),
    };
    const differs = (a, b) => Object.keys(a).some(key => Math.abs(toCents(a[key]) - toCents(b[key])) > 1);
    if (differs(declared, activeTotals)) {
      const explainedByVoids = !differs(declared, includingVoided);
      issue(explainedByVoids ? 'info' : 'warning', explainedByVoids ? 'VOIDED_INCLUDED' : 'TICKET_AMOUNT_MISMATCH',
        explainedByVoids
          ? `${path} : les totaux déclarés incluent les annulations dans le brut et les déductions. Le net est conservé ; une annulation n’est pas une économie commerciale.`
          : `${path} : écart entre les totaux déclarés et les lignes actives (brut ${sumMoney([declared.gross, -activeTotals.gross])} €, remises ${sumMoney([declared.discount, -activeTotals.discount])} €, net ${sumMoney([declared.net, -activeTotals.net])} €, fidélité ${sumMoney([declared.cashback, -activeTotals.cashback])} €).`);
    }
    if (Math.abs(toCents(declared.gross) - toCents(declared.discount) - toCents(declared.net)) > 1) {
      issue('warning', 'TICKET_EQUATION_MISMATCH', `${path} : brut déclaré − remises déclarées différent du net déclaré.`);
    }
    if (ticket.status !== 'VALIDATED') issue('warning', 'TICKET_STATUS', `${path} : statut ${ticket.status ?? 'absent'} ; ticket conservé dans le périmètre.`);
    return {
      ...ticket, ticket_id: ticketId,
      store_brand: String(ticket.store_brand ?? ticket.enseigne ?? 'Enseigne inconnue'),
      store_city: String(ticket.store_city ?? ticket.ville ?? ''),
      gross_total: sumMoney([declared.gross]), discount_total: sumMoney([declared.discount]),
      net_paid: sumMoney([declared.net]), loyalty_cashback: sumMoney([declared.cashback]), items,
    };
  });
  // Preserve object-form aliases but expose a list with stable IDs to the view.
  const aliases = collectionEntries(payload.alias_mappings, 'alias_mappings').map(([key, value]) => {
    if (!isRecord(value)) dataError(`alias_mappings.${key}`, 'objet attendu.');
    return { mapping_id: key, ...value };
  });
  const data = { ...payload, products_catalog: [...catalogMap].map(([id, product]) => ({ ...product, canonical_id: id })), alias_mappings: aliases, tickets_history: tickets };
  const summaryFields = {
    total_ttc_before_discounts_eur: 'gross_total', total_discounts_ttc_eur: 'discount_total',
    total_ttc_paid_eur: 'net_paid', total_loyalty_cashback_ttc_eur: 'loyalty_cashback',
  };
  if (isRecord(payload.summary_stats)) {
    for (const [key, field] of Object.entries(summaryFields)) {
      if (payload.summary_stats[key] != null && Math.abs(toCents(readNumber(payload.summary_stats[key], `summary_stats.${key}`)) - toCents(sumMoney(tickets.map(t => t[field])))) > 1) {
        issue('warning', 'SUMMARY_MISMATCH', `summary_stats.${key} : total différent de la somme des tickets.`);
      }
    }
    if (payload.summary_stats.total_tickets != null && payload.summary_stats.total_tickets !== tickets.length) {
      issue('warning', 'SUMMARY_COUNT_MISMATCH', 'summary_stats.total_tickets : nombre différent des tickets présents.');
    }
  }
  return { data, issues };
}

/** One in-flight request, bounded in time. No storage, import, or fallback source. */
export function createDriveClient({ url = CONFIG.appsScriptUrl, timeoutMs = CONFIG.requestTimeoutMs,
  fetchImpl = globalThis.fetch, now = Date.now, timers = globalThis } = {}) {
  let pending = null;
  return {
    load() {
      if (pending) return pending;
      pending = (async () => {
        const controller = new AbortController();
        let timer;
        try {
          const timeout = new Promise((_, reject) => {
            timer = timers.setTimeout(() => {
              controller.abort();
              reject(new Error(`Délai de lecture Drive dépassé (${timeoutMs / 1000} s). Réessayez.`));
            }, timeoutMs);
          });
          // Timeout also covers response.json(), not just reception of headers.
          const request = (async () => {
            const endpoint = new URL(url);
            endpoint.searchParams.set('t', now());
            const response = await fetchImpl(endpoint.href, { method: 'GET', redirect: 'follow', signal: controller.signal, cache: 'no-store' });
            if (!response.ok) throw new Error(`Erreur Drive HTTP ${response.status}.`);
            let rawData;
            try { rawData = await response.json(); }
            catch { throw new Error('Réponse Drive invalide : JSON attendu. Vérifiez le déploiement Apps Script et ses droits d’accès.'); }
            if (rawData?.error) throw new Error(String(rawData.error));
            return { rawData, ...normalizeMasterData(rawData) };
          })();
          return await Promise.race([request, timeout]);
        } finally {
          timers.clearTimeout(timer);
        }
      })().finally(() => { pending = null; });
      return pending;
    },
  };
}
