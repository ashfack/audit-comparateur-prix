import { escapeHtml, fmtEur, TIER_STYLES } from '../format.js';
import { selectData, sumMoney, computeDashboard, groupMoney, summarizeStores } from '../calculations.js';

import { column, amountColumns, tableHead, tableRows, renderChartPanels } from './components.js';
import { createDashboardCharts } from './charts.js';

export function createDashboardView(state, ui) {
  renderChartPanels();
  const storeColumns = [
    column('Enseigne', 'store', { className: 'font-semibold text-slate-900' }),
    column('Tickets', 'tickets', { align: 'center', className: 'font-mono-num' }),
    column('Articles', 'lines', { align: 'center', className: 'font-mono-num text-slate-600' }),
    ...amountColumns({ gross: 'gross', discount: 'discount', net: 'net', cashback: 'cashback' }, { discountLabel: 'Remises' }),
    column('Coût Réel', row => fmtEur(sumMoney([row.net, -row.cashback])), { align: 'right', className: 'font-mono-num font-bold text-slate-900 bg-slate-50/70' }),
  ];
  document.getElementById('storeSummaryHead').innerHTML = tableHead(storeColumns);
  const charts = createDashboardCharts();
  function renderDashboard() {
    ui.updateHeaderAndFooterMetadata();
    const { filteredTickets, activeItems, basis } = selectData(state.data, state.filters);
    document.getElementById("scopeBasis").textContent = basis;

    const { totalTickets, totalGross, totalDiscount, totalNet, totalCashback,
      realNetCost, totalSaved, discountRate, avgGross, avgNet } = computeDashboard(filteredTickets);
    const money = amount => state.data ? fmtEur(amount) : '—';
    const values = {
      kpiTicketsCount: state.data ? totalTickets : '—',
      kpiLinesSub: state.data ? `${activeItems.length} ligne(s) d'achat active(s)` : 'Aucune donnée chargée',
      kpiGrossTotal: money(totalGross),
      kpiAvgBasket: `Panier brut moy. : ${money(avgGross)}`,
      kpiDiscountTotal: state.data ? `-${money(totalDiscount)}` : '—',
      kpiDiscountRate: `Taux remise : ${state.data ? discountRate.toFixed(2).replace('.', ',') + ' %' : '—'}`,
      kpiNetPaid: money(totalNet),
      kpiNetAvg: `Panier net moy. : ${money(avgNet)}`,
      kpiCashbackTotal: money(totalCashback),
      kpiRealNetCost: money(realNetCost),
      kpiTotalSaved: `Économie globale : ${money(totalSaved)}`,
    };
    for (const [id, value] of Object.entries(values)) document.getElementById(id).textContent = value;

    if (state.data) {
      const voidedCount = filteredTickets.reduce(
        (acc, t) => acc + t.filtered_items.filter((i) => Boolean(i.is_voided)).length,
        0
      );
      document.getElementById("activeScopeSummary").innerHTML = `
        Périmètre actif : <span class="font-semibold text-slate-800">${totalTickets} ticket(s)</span> •
        <span class="font-semibold text-slate-800">${activeItems.length} ligne(s) valide(s)</span>
        ${voidedCount > 0 ? `<span class="text-rose-600 font-medium">(${voidedCount} ligne annulée exclue)</span>` : ""}
      `;
    }

    const stores = summarizeStores(filteredTickets);
    const tiers = groupMoney(activeItems, 'tier', 'net_amount', 'NATIONAL');
    renderTierBreakdown(tiers);
    charts.render({ categories: groupMoney(activeItems, 'category', 'net_amount', 'Autre'), stores, tickets: filteredTickets, tiers });
    renderStoreSummaryTable(stores);
  }

  function renderTierBreakdown(sortedTiers) {
    const totalTierSum = sumMoney(sortedTiers.map(([, value]) => value));
    document.getElementById("tierBreakdownList").innerHTML = sortedTiers.length > 0
      ? sortedTiers.map(([tier, val]) => {
          const pct = totalTierSum > 0 ? ((val / totalTierSum) * 100).toFixed(1) : "0.0";
          const color = TIER_STYLES[tier]?.color ?? "#64748b";
          return `
            <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200/80">
              <div class="flex items-center justify-between font-semibold text-slate-800">
                <span class="flex items-center gap-1.5">
                  <span class="w-2.5 h-2.5 rounded-full" style="background:${color}"></span>
                  ${escapeHtml(tier)}
                </span>
                <span class="font-mono-num">${fmtEur(val)}</span>
              </div>
              <div class="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                <span>${escapeHtml(TIER_STYLES[tier]?.label ?? tier)}</span>
                <span class="font-mono-num font-semibold text-slate-700">${pct.replace(".", ",")} %</span>
              </div>
            </div>
          `;
        }).join("")
      : `<div class="text-slate-400 text-center">Aucune donnée de gamme</div>`;
  }

  function renderStoreSummaryTable(rows) {
    document.getElementById('storeSummaryBody').innerHTML = tableRows(rows, storeColumns);
  }

  return { renderDashboard };
}
