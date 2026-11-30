export const DEFAULT_FILTERS = Object.freeze({ store: 'ALL', month: 'ALL', category: 'ALL', tier: 'ALL' });

export function createState() {
  return {
    data: null,
    rawData: null,
    issues: [],
    filters: { ...DEFAULT_FILTERS },
    activeTab: 'dashboard',
    priceMode: 'net',
    expandedTicketIds: new Set(),
    source: { status: 'idle', loadedAt: null, error: null },
  };
}

// Also used after a new Drive response: controls and state must agree.
export function synchronizeFilters(state, choices) {
  for (const key of Object.keys(DEFAULT_FILTERS)) {
    if (state.filters[key] !== 'ALL' && !choices[key].includes(state.filters[key])) {
      state.filters[key] = 'ALL';
    }
  }
}
