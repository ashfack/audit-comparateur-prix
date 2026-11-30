import { escapeHtml, getTierBadgeClass, fmtEur } from '../format.js';

// A column owns its label, alignment and cell rendering. Plain values are escaped;
// custom HTML must be explicitly supplied through a render function.
export function column(label, value, { align = 'left', className = '', render } = {}) {
  return { label, align, className, render: render ?? (row => escapeHtml(typeof value === 'function' ? value(row) : row[value])) };
}

export function tableHead(columns, { compact = false } = {}) {
  const padding = compact ? 'py-2.5' : 'py-3';
  return `<tr class="bg-slate-50 border-b border-slate-200 ${compact ? 'text-[11px]' : 'text-xs'} font-semibold text-slate-500 uppercase tracking-wider">
    ${columns.map(col => `<th scope="col" class="${padding} px-4 text-${col.align}">${escapeHtml(col.label)}</th>`).join('\n')}
  </tr>`;
}

export function tableRows(rows, columns, { compact = false, rowClass = 'hover:bg-slate-50 transition align-top', empty = 'Aucune donnée disponible.' } = {}) {
  const padding = compact ? 'py-2.5' : 'py-3';
  if (!rows.length) return `<tr><td colspan="${columns.length}" class="py-8 text-center text-slate-500">${escapeHtml(empty)}</td></tr>`;
  return rows.map(row => `
    <tr class="${typeof rowClass === 'function' ? rowClass(row) : rowClass}">
      ${columns.map(col => `<td class="${padding} px-4 text-${col.align} ${col.className}">${col.render(row)}</td>`).join('\n')}
    </tr>
  `).join('');
}

export function amountColumns(fields, { discountLabel = 'Remise', cashbackPrefix = '' } = {}) {
  const numeric = 'font-mono-num';
  return [
    column('Brut TTC', row => fmtEur(row[fields.gross]), { align: 'right', className: `${numeric} text-slate-700` }),
    column(discountLabel, row => row[fields.discount] > 0 ? '-' + fmtEur(row[fields.discount]) : '0,00 €', { align: 'right', className: `${numeric} text-emerald-700` }),
    column('Net Payé', row => fmtEur(row[fields.net]), { align: 'right', className: `${numeric} font-bold text-slate-900` }),
    column('Cagnotte', row => row[fields.cashback] > 0 ? cashbackPrefix + fmtEur(row[fields.cashback]) : '—', { align: 'right', className: `${numeric} text-amber-700` }),
  ];
}

export function categoryCell(item, { compact = false } = {}) {
  return `<div class="text-slate-700">${escapeHtml(item.category)}</div>
    ${tierBadge(item.tier, { compact })}`;
}

export function tierBadge(tier, { compact = false } = {}) {
  const spacing = compact ? 'mt-0.5 px-1.5 py-0.2' : 'mt-1 px-2 py-0.5';
  return `<span class="inline-block rounded border text-[10px] font-semibold ${spacing} ${getTierBadgeClass(tier)}">${escapeHtml(tier)}</span>`;
}

export function aliasTags(aliases, { roomy = false } = {}) {
  const padding = roomy ? 'px-2' : 'px-1.5';
  return (Array.isArray(aliases) ? aliases : []).map(alias =>
    `<span class="font-mono text-[11px] ${padding} py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">${escapeHtml(alias)}</span>`
  ).join('');
}

const DASHBOARD_PANELS = [
  {
    id: 'chartCategory', title: 'Dépenses Nettes par Catégorie',
    subtitle: 'Répartition TTC payée par rayon alimentaire et non-alimentaire', badge: 'TTC Payé (€)',
  },
  {
    id: 'chartStore', title: 'Part de Dépenses par Enseigne',
    subtitle: 'Comparaison des montants nets encaissés par distributeur', badge: 'Enseignes',
  },
  {
    id: 'chartTimeline', title: 'Évolution Chronologique des Paniers',
    subtitle: 'Montant brut vs net payé par passage en caisse', badge: 'Sessions', accent: true,
  },
  {
    id: 'chartTier', title: 'Ventilation par Gamme (Tier Produit)',
    subtitle: 'NATIONAL vs MDD vs ARTISANAL vs UNBRANDED (Vrac/F&L)', badge: 'Structure Panier', legendId: 'tierBreakdownList',
  },
];

export function renderChartPanels() {
  document.getElementById('dashboardCharts').innerHTML = DASHBOARD_PANELS.map(panel => `
    <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-2xs">
      <div class="flex items-center justify-between mb-4">
        <div>
          <h2 class="text-base font-bold text-slate-900">${escapeHtml(panel.title)}</h2>
          <p class="text-xs text-slate-500">${escapeHtml(panel.subtitle)}</p>
        </div>
        <span class="text-xs font-mono ${panel.accent ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600'} px-2.5 py-1 rounded-md">${escapeHtml(panel.badge)}</span>
      </div>
      ${panel.legendId ? `
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center h-72">
          <div class="h-56 relative"><canvas id="${panel.id}"></canvas></div>
          <div id="${panel.legendId}" class="space-y-2.5 text-xs"></div>
        </div>` : `
        <div class="h-72 relative"><canvas id="${panel.id}"></canvas></div>`}
    </div>
  `).join('');
}
