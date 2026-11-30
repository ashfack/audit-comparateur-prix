import { toStr, matchesSearch, getTicketShortBadge, escapeHtml, fmtEur, fmtUnitPrice, fmtDateFr } from '../format.js';
import { selectData } from '../calculations.js';

import { column, amountColumns, tableHead, tableRows, categoryCell } from './components.js';

import { icon } from './icons.js';

export function createTicketsView(state) {
  const itemColumns = [
    column('#', 'line_no', { className: 'font-mono text-slate-400' }),
    column('Libellé Brut Ticket & Produit Canonique', null, { render: item => `
      <div class="flex items-center gap-2">
        <span class="font-mono text-[11px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">${escapeHtml(item.raw_label)}</span>
        ${item.is_voided ? '<span class="no-underline inline-block px-2 py-0.5 rounded bg-rose-600 text-white text-[10px] font-bold uppercase tracking-wide">ANNULÉ (is_voided)</span>' : ''}
      </div>
      <div class="font-semibold text-slate-900 mt-1">${escapeHtml(item.canonical_name)}</div>` }),
    column('Catégorie / Gamme', null, { render: item => categoryCell(item, { compact: true }) }),
    column('Qté / Poids / Vol.', item => `${item.norm_qty} ${item.unit === 'unit' ? 'u' : item.unit}`, { align: 'right', className: 'font-mono-num' }),
    ...amountColumns({ gross: 'gross_amount', discount: 'discount_amount', net: 'net_amount', cashback: 'loyalty_amount' }, { cashbackPrefix: '+' }),
    column('Prix Unitaire Norm.', item => fmtUnitPrice(item.normalized_unit_price_ttc, item.unit), { align: 'right', className: 'font-mono-num font-semibold text-emerald-800 bg-emerald-50/40' }),
  ];
  const itemTableHead = tableHead(itemColumns, { compact: true });
  function renderTicketsExplorer() {
    const { filteredTickets } = selectData(state.data, state.filters);
    const searchQ = document.getElementById('ticketSearchInput').value;
    const visibleTickets = filteredTickets.filter(ticket => matchesSearch(searchQ, [
      ticket.ticket_id, ticket.store_brand, ticket.store_city, ticket.date, fmtDateFr(ticket.date),
      ...ticket.filtered_items.flatMap(item => [item.raw_label, item.canonical_name]),
    ]));

    const container = document.getElementById("ticketsListContainer");
    if (visibleTickets.length === 0) {
      container.innerHTML = `<div class="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-500">Aucun ticket disponible.</div>`;
      return;
    }

    container.innerHTML = visibleTickets.map((t) => {
      const ticketKey = toStr(t.ticket_id);
      const isOpen = state.expandedTicketIds.has(ticketKey);
      const hasVoided = t.filtered_items.some((i) => Boolean(i.is_voided));
      const shortBadge = getTicketShortBadge(ticketKey);

      return `
        <div class="bg-white rounded-xl border ${hasVoided ? "border-amber-300" : "border-slate-200"} overflow-hidden shadow-2xs">
          <button type="button" data-ticket-id="${escapeHtml(ticketKey)}" aria-expanded="${isOpen}" class="w-full text-left px-5 py-4 bg-slate-50/70 hover:bg-slate-100/80 transition flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div class="flex items-start sm:items-center gap-3">
              <div class="h-9 w-9 rounded-lg bg-slate-900 text-white font-mono text-xs font-bold flex items-center justify-center shrink-0">
                #${escapeHtml(shortBadge)}
              </div>
              <div>
                <div class="flex flex-wrap items-center gap-2">
                  <span class="font-bold text-slate-900 text-base">${escapeHtml(t.store_brand)}</span>
                  <span class="text-xs px-2 py-0.5 rounded-md bg-slate-200/70 text-slate-700 font-medium">${escapeHtml(t.store_city)}</span>
                  <span class="text-xs font-mono text-slate-500">${escapeHtml(fmtDateFr(t.date))}</span>
                  ${hasVoided ? `<span class="text-[11px] px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-semibold border border-rose-200">1 ligne annulée</span>` : ""}
                </div>
                <div class="text-xs text-slate-500 mt-0.5">
                  ID : <span class="font-mono">${escapeHtml(ticketKey)}</span> • ${t.filtered_items.filter((i) => !Boolean(i.is_voided)).length} article(s) retenu(s)
                  ${t.notes ? `<span class="text-amber-700 font-medium ml-2">• ${escapeHtml(t.notes)}</span>` : ""}
                </div>
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-4 sm:gap-6">
              <div class="text-right">
                <div class="text-[11px] uppercase text-slate-400 font-semibold">Brut</div>
                <div class="font-mono-num text-sm text-slate-600">${fmtEur(t.filtered_gross)}</div>
              </div>
              <div class="text-right">
                <div class="text-[11px] uppercase text-emerald-600 font-semibold">Remise</div>
                <div class="font-mono-num text-sm font-semibold text-emerald-700">-${fmtEur(t.filtered_discount)}</div>
              </div>
              <div class="text-right">
                <div class="text-[11px] uppercase text-slate-500 font-semibold">Net Payé</div>
                <div class="font-mono-num text-base font-bold text-slate-900">${fmtEur(t.filtered_net)}</div>
              </div>
              ${t.filtered_cashback > 0
                ? `<div class="text-right">
                    <div class="text-[11px] uppercase text-amber-600 font-semibold">Cagnotte</div>
                    <div class="font-mono-num text-sm font-semibold text-amber-700">+${fmtEur(t.filtered_cashback)}</div>
                  </div>`
                : ""}
              <div class="text-slate-400">
                ${icon('chevron', `h-5 w-5 transform transition-transform ${isOpen ? 'rotate-180' : ''}`)}
              </div>
            </div>
          </button>

          ${isOpen ? `
            <div class="border-t border-slate-200 overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>${itemTableHead}</thead>
                <tbody class="divide-y divide-slate-100 text-xs">
                  ${tableRows(t.filtered_items, itemColumns, {
                    compact: true,
                    rowClass: item => item.is_voided ? 'bg-rose-50/70 text-slate-400 line-through' : 'hover:bg-slate-50',
                  })}
                </tbody>
              </table>
            </div>
          ` : ""}
        </div>
      `;
    }).join("");
  }
  return { renderTicketsExplorer };
}
