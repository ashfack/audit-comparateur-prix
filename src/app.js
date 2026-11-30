import { APP_VERSION } from './config.js';
import { createState } from './state.js';
import { createDriveClient } from './data.js';
import { selectData } from './calculations.js';
import { toStr, escapeHtml } from './format.js';
import { createCsv, downloadFile } from './exports.js';
import { createFilterControls } from './views/controls.js';
import { renderIcons } from './views/icons.js';
import { createUI } from './ui.js';
import { createDashboardView } from './views/dashboard.js';
import { createComparatorView } from './views/comparator.js';
import { createTicketsView } from './views/tickets.js';
import { createCatalogView } from './views/catalog.js';

// Composition root. This is the only place that connects network, state and views.
export function startApp({ client = createDriveClient() } = {}) {
  const state = createState();
  const ui = createUI(state);
  const dashboard = createDashboardView(state, ui);
  const comparator = createComparatorView(state, ui);
  const tickets = createTicketsView(state, ui);
  const catalog = createCatalogView(state, ui);
  const byId = id => document.getElementById(id);
  const filterControls = createFilterControls(state, refreshAllViews);
  renderIcons();
  let refreshPromise = null;

  function renderIssues() {
    const warnings = state.issues.filter(issue => issue.level === 'warning').length;
    byId('dataQualityPanel').classList.toggle('hidden', !state.issues.length);
    byId('dataQualitySummary').textContent = `Contrôles des données : ${warnings} alerte(s), ${state.issues.length - warnings} information(s)`;
    byId('dataQualityList').innerHTML = state.issues.map(issue => `<li>${escapeHtml(issue.message)}</li>`).join('');
  }

  function refreshAllViews() {
    const errors = [];
    // A broken chart/view must not prevent other views from being refreshed.
    for (const render of [dashboard.renderDashboard, comparator.renderComparator, tickets.renderTicketsExplorer, catalog.renderCatalogAndAliases, renderIssues]) {
      try { render(); } catch (error) { errors.push(error); console.error('[AUDIT_VIEW_ERROR]', error); }
    }
    if (errors.length) {
      ui.showErrorBanner('Erreur d’affichage', errors.map(error => error.message).join(' • '));
      return false;
    }
    return true;
  }

  function sourceStatus(status, text) {
    state.source.status = status;
    const colors = {
      loading: 'bg-amber-500/20 text-amber-300 border-amber-500/30',
      ready: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30',
      error: 'bg-rose-500/20 text-rose-300 border-rose-500/30',
    };
    byId('sourceStatusBadge').textContent = text;
    byId('sourceStatusBadge').className = `inline-flex items-center px-2 py-0.5 rounded-md text-xs font-mono font-medium border ${colors[status]}`;
  }

  function setLoading(loading) {
    for (const id of ['refreshDriveBtn', 'retryDriveBannerBtn']) {
      byId(id).disabled = loading;
      byId(id).setAttribute('aria-busy', String(loading));
    }
    for (const id of ['exportCsvBtn', 'exportJsonBtn']) byId(id).disabled = loading || !state.data;
  }

  function refreshDrive(notify = false) {
    if (refreshPromise) return refreshPromise;
    sourceStatus('loading', 'Synchro Drive…');
    state.source.error = null;
    ui.hideDriveError();
    setLoading(true);
    refreshPromise = (async () => {
      try {
        const result = await client.load();
        state.data = result.data;
        state.rawData = result.rawData;
        state.issues = result.issues;
        state.source.loadedAt = new Date().toISOString();
        const ids = new Set(state.data.tickets_history.map(ticket => ticket.ticket_id));
        for (const id of state.expandedTicketIds) if (!ids.has(id)) state.expandedTicketIds.delete(id);
        filterControls.populate();
        const log = result.rawData._fetch_log ?? {};
        byId('matchedFileLog').textContent = `Fichier : ${toStr(log.matched_file_name, 'master.json')}${log.version != null ? ' (v' + log.version + ')' : ''} • ${state.data.tickets_history.length} tickets`;
        if (refreshAllViews()) {
          sourceStatus('ready', 'Drive OK');
          if (notify) ui.showToast('Données actualisées depuis Drive.');
        } else sourceStatus('error', 'Erreur d’affichage');
      } catch (error) {
        // Strict mode: never leave stale data looking like a successful refresh.
        state.data = null;
        state.rawData = null;
        state.issues = [];
        state.expandedTicketIds.clear();
        state.source.error = error.message;
        state.source.loadedAt = null;
        filterControls.populate();
        refreshAllViews();
        sourceStatus('error', 'Erreur Drive');
        byId('matchedFileLog').textContent = 'Échec de lecture Apps Script';
        byId('subtitleInfo').textContent = 'Source Google Drive indisponible • aucune donnée de secours';
        ui.showErrorBanner('Impossible de charger les données depuis Google Drive', error.message, true);
        if (notify) ui.showToast(error.message, true);
      } finally {
        setLoading(false);
      }
    })().finally(() => { refreshPromise = null; });
    return refreshPromise;
  }

  function bind(id, event, handler) { byId(id).addEventListener(event, handler); }
  bind('refreshDriveBtn', 'click', () => refreshDrive(true));
  bind('retryDriveBannerBtn', 'click', () => refreshDrive(true));
  document.querySelectorAll('.nav-tab').forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.tab === state.activeTab));
    button.addEventListener('click', () => {
      state.activeTab = button.dataset.tab;
      document.querySelectorAll('.nav-tab').forEach(tab => {
        const selected = tab.dataset.tab === state.activeTab;
        tab.classList.toggle('tab-active', selected);
        tab.setAttribute('aria-pressed', String(selected));
      });
      for (const name of ['dashboard', 'comparator', 'tickets', 'catalog']) {
        byId('view-' + name).classList.toggle('hidden', name !== state.activeTab);
      }
    });
  });
  const priceButtons = { net: 'priceModeNetBtn', effective: 'priceModeEffectiveBtn', gross: 'priceModeGrossBtn' };
  for (const [mode, id] of Object.entries(priceButtons)) {
    byId(id).setAttribute('aria-pressed', String(mode === state.priceMode));
    bind(id, 'click', () => {
      state.priceMode = mode;
      for (const [value, buttonId] of Object.entries(priceButtons)) {
        byId(buttonId).setAttribute('aria-pressed', String(value === mode));
        byId(buttonId).className = value === mode
          ? 'px-3 py-1.5 rounded-md text-xs font-semibold bg-white text-slate-900 shadow-2xs transition'
          : 'px-3 py-1.5 rounded-md text-xs font-semibold text-slate-600 hover:text-slate-900 transition';
      }
      comparator.renderComparator();
    });
  }
  bind('onlyMultiCompareCheckbox', 'change', comparator.renderComparator);
  bind('comparatorSearchInput', 'input', comparator.renderComparator);
  bind('comparatorUnitFilter', 'change', comparator.renderComparator);
  bind('ticketSearchInput', 'input', tickets.renderTicketsExplorer);
  bind('catalogSearchInput', 'input', catalog.renderCatalogAndAliases);
  bind('expandAllTicketsBtn', 'click', () => {
    state.data?.tickets_history.forEach(ticket => state.expandedTicketIds.add(ticket.ticket_id));
    tickets.renderTicketsExplorer();
  });
  bind('collapseAllTicketsBtn', 'click', () => { state.expandedTicketIds.clear(); tickets.renderTicketsExplorer(); });
  bind('ticketsListContainer', 'click', event => {
    const button = event.target.closest('button[data-ticket-id]');
    if (!button || !byId('ticketsListContainer').contains(button)) return;
    const id = button.dataset.ticketId;
    if (state.expandedTicketIds.has(id)) state.expandedTicketIds.delete(id);
    else state.expandedTicketIds.add(id);
    tickets.renderTicketsExplorer();
  });
  bind('exportCsvBtn', 'click', () => {
    if (!state.data) return;
    const { activeItems } = selectData(state.data, state.filters);
    downloadFile(createCsv(activeItems), 'audit_tickets_export.csv', 'text/csv;charset=utf-8;');
    ui.showToast(`Export CSV : ${activeItems.length} lignes actives.`);
  });
  bind('exportJsonBtn', 'click', () => {
    if (!state.rawData) return;
    // Export original Drive data, not view-specific normalized objects.
    downloadFile(JSON.stringify(state.rawData, null, 2), 'grocery_audit_master_v3.json', 'application/json');
  });
  byId('appVersionBadge').textContent = `Application ${APP_VERSION}`;
  window.addEventListener('unhandledrejection', event => {
    console.error('[AUDIT_UNHANDLED_REJECTION]', event.reason);
    ui.showToast(`Erreur asynchrone : ${event.reason?.message ?? String(event.reason)}`, true);
  });
  filterControls.populate();
  refreshAllViews();
  const ready = refreshDrive();
  return { state, ready, refreshDrive };
}
