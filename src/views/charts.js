import { fmtEur, fmtDateFr, TIER_STYLES } from '../format.js';

const CATEGORY_COLORS = ['#059669', '#0284c7', '#d97706', '#4f46e5', '#10b981', '#6366f1', '#f59e0b', '#64748b', '#0ea5e9', '#8b5cf6'];
const NET_CHART_LABEL = 'Net Payé TTC (€)';
const euroTooltip = context => ` ${fmtEur(context.raw)}`;

function cartesianOptions({ horizontal = false, title, legend = false, label = euroTooltip } = {}) {
  const values = { grid: { color: '#f1f5f9' }, ticks: { callback: value => `${value} €`, font: { size: 11 } } };
  const labels = { grid: { display: false }, ticks: { font: horizontal ? { size: 11, weight: '500' } : { size: 10 } } };
  return {
    indexAxis: horizontal ? 'y' : 'x',
    plugins: {
      legend: legend ? { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } } : { display: false },
      tooltip: { callbacks: { label, ...(title ? { title } : {}) } },
    },
    scales: { x: horizontal ? values : labels, y: horizontal ? labels : values },
  };
}

function barData(rows, color, { label = value => value, hoverColor } = {}) {
  return {
    labels: rows.map(([name]) => label(name)),
    datasets: [{
      label: NET_CHART_LABEL,
      data: rows.map(([, value]) => value),
      backgroundColor: color, borderRadius: 6,
      ...(hoverColor ? { hoverBackgroundColor: hoverColor } : {}),
    }],
  };
}

// The manager owns Chart instances; every chart shares its creation and cleanup.
export function createDashboardCharts() {
  const instances = new Map();
  function replace(id, type, data, options) {
    instances.get(id)?.destroy();
    instances.set(id, new Chart(document.getElementById(id), {
      type, data, options: { responsive: true, maintainAspectRatio: false, ...options },
    }));
  }

  function render({ categories, stores, tickets, tiers }) {
    if (typeof Chart === 'undefined') {
      document.getElementById('tierBreakdownList').textContent = 'Graphiques indisponibles : la bibliothèque Chart.js n’a pas pu être chargée. Les tableaux restent disponibles.';
      return;
    }
    try {
      replace('chartCategory', 'bar', barData(categories, CATEGORY_COLORS), cartesianOptions({ horizontal: true }));
      const storeRows = stores.map(store => [store.store, store.net]);
      replace('chartStore', 'bar', barData(storeRows, '#1e293b', {
        label: name => name.length > 22 ? name.slice(0, 20) + '…' : name, hoverColor: '#059669',
      }), cartesianOptions({ title: items => storeRows[items[0].dataIndex]?.[0] ?? '' }));

      const chronological = [...tickets].sort((a, b) => a.date.localeCompare(b.date));
      const series = [
        { label: NET_CHART_LABEL, field: 'filtered_net', color: '#059669', fill: true, pointRadius: 4 },
        { label: 'Brut Avant Remise (€)', field: 'filtered_gross', color: '#94a3b8', fill: false, pointRadius: 3, borderDash: [5, 5] },
      ];
      replace('chartTimeline', 'line', {
        labels: chronological.map(ticket => fmtDateFr(ticket.date).slice(0, 5)),
        datasets: series.map(series => ({
          label: series.label, data: chronological.map(ticket => ticket[series.field]),
          borderColor: series.color, fill: series.fill, tension: 0.3, pointRadius: series.pointRadius,
          pointBackgroundColor: series.fill ? '#059669' : '#64748b',
          ...(series.fill ? { backgroundColor: 'rgba(5, 150, 105, 0.12)' } : { borderDash: series.borderDash }),
        })),
      }, cartesianOptions({
        legend: true,
        title: items => {
          const ticket = chronological[items[0].dataIndex];
          return ticket ? `${fmtDateFr(ticket.date)} — ${ticket.store_brand} (${ticket.store_city})` : '';
        },
        label: context => ` ${context.dataset.label} : ${fmtEur(context.raw)}`,
      }));

      replace('chartTier', 'doughnut', {
        labels: tiers.map(([tier]) => TIER_STYLES[tier]?.label ?? tier),
        datasets: [{
          data: tiers.map(([, value]) => value),
          backgroundColor: tiers.map(([tier]) => TIER_STYLES[tier]?.color ?? '#94a3b8'),
          borderWidth: 2, borderColor: '#ffffff',
        }],
      }, { cutout: '62%', plugins: { legend: { display: false }, tooltip: { callbacks: { label: euroTooltip } } } });
    } catch (error) {
      console.error('[AUDIT_CHART_ERROR]', error);
    }
  }
  return { render };
}
