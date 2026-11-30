import { toLowerStr, escapeHtml, fmtUnitPrice, fmtDateFr } from '../format.js';
import { selectData, buildComparison } from '../calculations.js';

import { column, tableHead, tableRows, categoryCell } from './components.js';

export function createComparatorView(state) {
  const comparisonColumns = [
    column('Produit Canonique / Groupe', null, { render: product => `
      <div class="font-bold text-slate-900">${escapeHtml(product.canonical_name)}</div>
      <div class="text-[11px] font-mono text-slate-500 mt-0.5">${escapeHtml(product.canonical_id)} • ${escapeHtml(product.group_id)}</div>` }),
    column('Catégorie & Gamme', null, { render: categoryCell }),
    column('Relevés', null, { align: 'center', render: product => `
      <span class="font-mono-num font-semibold text-slate-800">${product.observations.length}x</span>
      <div class="text-[11px] text-slate-500">${product.distinctStores} enseigne(s)</div>` }),
    column('Meilleur Prix', product => fmtUnitPrice(product.minPrice, product.unit), { align: 'right', className: 'font-mono-num font-bold text-emerald-700' }),
    column('Prix Max', product => fmtUnitPrice(product.maxPrice, product.unit), { align: 'right', className: 'font-mono-num text-slate-600' }),
    column('Écart %', null, { align: 'center', render: product => product.observations.length > 1
      ? `<span class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-mono font-bold ${product.spreadPct >= 10 ? 'bg-amber-100 text-amber-800' : product.spreadPct > 0 ? 'bg-slate-100 text-slate-700' : 'bg-emerald-50 text-emerald-700'}">+${product.spreadPct.toFixed(1).replace('.', ',')} %</span>`
      : '<span class="text-xs text-slate-400">Unique</span>' }),
    column('Détail par Enseigne & Date', null, { render: product => `<div class="flex flex-wrap">${observationBadges(product)}</div>` }),
  ];
  document.getElementById('comparatorHead').innerHTML = tableHead(comparisonColumns);
  function renderComparator() {
    const { activeItems } = selectData(state.data, state.filters);
    const searchQ = toLowerStr(document.getElementById("comparatorSearchInput").value).trim();
    const unitFilter = document.getElementById("comparatorUnitFilter").value;
    const onlyMulti = document.getElementById("onlyMultiCompareCheckbox").checked;

    const productsList = buildComparison(state.data, activeItems, {
      search: searchQ, unit: unitFilter, onlyMulti, mode: state.priceMode
    });
    const topSpreads = productsList.filter((p) => p.observations.length > 1).slice(0, 3);
    document.getElementById("comparatorHighlights").innerHTML = topSpreads.length > 0
      ? topSpreads.map((p) => {
          const best = p.observations[0];
          const worst = p.observations[p.observations.length - 1];
          return `
            <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-2xs flex flex-col justify-between">
              <div>
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[11px] font-mono font-semibold text-slate-500">${escapeHtml(p.group_id)}</span>
                  <span class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-mono font-bold ${
                    p.spreadPct >= 10 ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"
                  }">Écart +${p.spreadPct.toFixed(1).replace(".", ",")} %</span>
                </div>
                <h3 class="mt-1.5 text-sm font-bold text-slate-900">${escapeHtml(p.canonical_name)}</h3>
              </div>
              <div class="mt-3 pt-3 border-t border-slate-100 space-y-1.5 text-xs">
                <div class="flex items-center justify-between">
                  <span class="text-emerald-700 font-semibold">★ ${escapeHtml(best.store_brand)}</span>
                  <span class="font-mono-num font-bold text-emerald-700">${fmtUnitPrice(best.unit_price, p.unit)}</span>
                </div>
                <div class="flex items-center justify-between text-slate-500">
                  <span>▲ ${escapeHtml(worst.store_brand)}</span>
                  <span class="font-mono-num">${fmtUnitPrice(worst.unit_price, p.unit)}</span>
                </div>
              </div>
            </div>
          `;
        }).join("")
      : "";

    document.getElementById('comparatorTableBody').innerHTML = tableRows(productsList, comparisonColumns, { empty: 'Aucun produit disponible.' });
  }

  function observationBadges(product) {
    const isComparable = product.observations.length > 1;
    return product.observations.map((obs, idx) => {
      const isBest = idx === 0 && isComparable;
      const isWorst = idx === product.observations.length - 1 && isComparable && product.spreadPct > 0.5;
      let cardStyle = "bg-slate-50 border-slate-200 text-slate-800";
      if (isBest) cardStyle = "bg-emerald-50 border-emerald-300 text-emerald-950 ring-1 ring-emerald-400/40";
      else if (isWorst) cardStyle = "bg-rose-50/60 border-rose-200 text-slate-800";

      return `
        <div class="inline-flex flex-col px-2.5 py-1.5 rounded-lg border text-xs ${cardStyle} mr-1.5 mb-1.5">
          <div class="flex items-center gap-1.5">
            <span class="font-semibold">${escapeHtml(obs.store_brand)}</span>
            ${isBest ? `<span class="px-1.5 py-0.2 rounded bg-emerald-600 text-white text-[10px] font-bold uppercase">Meilleur Prix</span>` : ""}
          </div>
          <div class="flex items-center justify-between gap-3 mt-0.5 text-[11px]">
            <span class="text-slate-500">${escapeHtml(fmtDateFr(obs.date))}</span>
            <span class="font-mono-num font-bold ${isBest ? "text-emerald-700" : "text-slate-900"}">${fmtUnitPrice(obs.unit_price, product.unit)}</span>
          </div>
        </div>
      `;
    }).join("");
  }

  return { renderComparator };
}
