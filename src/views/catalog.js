import { matchesSearch, escapeHtml } from '../format.js';

import { column, tableHead, tableRows, tierBadge, aliasTags } from './components.js';

export function createCatalogView(state) {
  const catalogColumns = [
    column('Canonical ID / Group ID', null, { render: product => `
      <div class="font-mono text-xs font-bold text-slate-900">${escapeHtml(product.canonical_id)}</div>
      <div class="font-mono text-[11px] text-slate-500 mt-0.5">${escapeHtml(product.group_id)}</div>` }),
    column('Nom Canonique Normalisé', 'canonical_name', { className: 'font-semibold text-slate-900' }),
    column('Marque & Gamme', null, { render: product => `
      <div class="text-xs text-slate-700 font-medium">${escapeHtml(product.brand || '—')}</div>
      ${tierBadge(product.tier || 'NATIONAL')}` }),
    column('Catégorie', product => product.category || '—', { className: 'text-xs text-slate-700' }),
    column('Unité Std', null, { className: 'font-mono text-xs text-slate-700', render: product => {
      const unit = product.standard_unit ?? product.default_unit ?? product.standard_measure ?? 'u';
      return `1 ${escapeHtml(unit === 'unit' ? 'u' : unit)} <span class="text-slate-400">(×${escapeHtml(product.unit_factor ?? product.unit_volume_or_weight ?? 1)})</span>`;
    } }),
    column('Libellés Bruts POS (`raw_aliases`)', null, { render: product => `<div class="flex flex-wrap gap-1">${aliasTags(product.raw_aliases)}</div>` }),
  ];
  document.getElementById('catalogHead').innerHTML = tableHead(catalogColumns);
  function renderCatalogAndAliases() {
    const aliases = state.data?.alias_mappings ?? [];
    document.getElementById("aliasCountBadge").textContent = `${aliases.length} Règle(s) active(s)`;

    document.getElementById("aliasMappingsGrid").innerHTML = aliases.length > 0
      ? aliases.map((m) => {
          const rawAliases = Array.isArray(m?.raw_aliases) ? m.raw_aliases : [];
          return `
            <div class="rounded-xl border border-slate-200 p-4 bg-white hover:border-emerald-300 transition">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-mono text-xs font-bold text-slate-900">${escapeHtml(m?.mapping_id || m?.canonical_id)} • ${escapeHtml(m?.canonical_id)}</span>
                <span class="px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold bg-amber-50 text-amber-800 border border-amber-200">${escapeHtml(m?.reason || "ALIAS")}</span>
              </div>
              <p class="text-xs text-slate-600 mt-2">${escapeHtml(m?.description)}</p>
              <div class="mt-3 flex flex-wrap gap-1.5">
                ${aliasTags(rawAliases, { roomy: true })}
              </div>
            </div>
          `;
        }).join("")
      : `<div class="col-span-2 text-center text-xs text-slate-400 py-4">Aucune règle d'alias chargée.</div>`;

    const rawCatalog = state.data?.products_catalog ?? [];

    const searchQ = document.getElementById('catalogSearchInput').value;
    const catalog = rawCatalog.filter(product => matchesSearch(searchQ, [
      product.canonical_id, product.group_id, product.canonical_name, product.brand, product.category,
      ...(Array.isArray(product.raw_aliases) ? product.raw_aliases : []),
    ]));

    document.getElementById('catalogTableBody').innerHTML = tableRows(catalog, catalogColumns, { empty: 'Aucun produit dans le catalogue.' });
  }

  return { renderCatalogAndAliases };
}
