import { DEFAULT_FILTERS, synchronizeFilters } from '../state.js';
import { getFilterChoices } from '../calculations.js';
import { icon } from './icons.js';

const GLOBAL_FILTERS = [
  { key: 'store', id: 'filterStore', label: 'Enseigne', all: 'Toutes les enseignes' },
  { key: 'month', id: 'filterMonth', label: 'Mois', all: 'Tous les mois' },
  { key: 'category', id: 'filterCategory', label: 'Catégorie', all: 'Toutes les catégories' },
  { key: 'tier', id: 'filterTier', label: 'Gamme / Tier', all: 'Toutes les gammes' },
];

export function createFilterControls(state, onChange) {
  document.getElementById('globalFilters').innerHTML = GLOBAL_FILTERS.map(filter => `
    <div>
      <label for="${filter.id}" class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">${filter.label}</label>
      <select id="${filter.id}" class="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-emerald-500 focus:bg-white focus:outline-none"></select>
    </div>
  `).join('') + `
    <div class="flex items-center gap-2">
      <button id="resetFiltersBtn" type="button" class="w-full inline-flex justify-center items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 text-sm font-medium transition">
        ${icon('refresh', 'h-4 w-4 text-slate-500')} Réinitialiser
      </button>
    </div>`;
  const monthLabel = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' });
  function populate() {
    const choices = getFilterChoices(state.data);
    synchronizeFilters(state, choices);
    for (const filter of GLOBAL_FILTERS) {
      const select = document.getElementById(filter.id);
      const options = [['ALL', filter.all], ...choices[filter.key].map(value => [
        value, filter.key === 'month' ? monthLabel.format(new Date(value + '-01T00:00:00Z')) : value,
      ])];
      select.replaceChildren(...options.map(([value, label]) => new Option(label, value)));
      select.value = state.filters[filter.key];
    }
  }
  for (const filter of GLOBAL_FILTERS) {
    document.getElementById(filter.id).addEventListener('change', event => {
      state.filters[filter.key] = event.target.value;
      onChange();
    });
  }
  document.getElementById('resetFiltersBtn').addEventListener('click', () => {
    Object.assign(state.filters, DEFAULT_FILTERS);
    populate();
    onChange();
  });
  return { populate };
}
