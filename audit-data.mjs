import { readFile } from 'node:fs/promises';
import { normalizeMasterData } from './src/data.js';
import { selectData, computeDashboard } from './src/calculations.js';
import { DEFAULT_FILTERS } from './src/state.js';

const filename = process.argv[2];
if (!filename) {
  console.error('Usage : node audit-data.mjs chemin/vers/master.json');
  process.exitCode = 1;
} else {
  try {
    const { data, issues } = normalizeMasterData(JSON.parse(await readFile(filename, 'utf8')));
    const selected = selectData(data, DEFAULT_FILTERS);
    console.log(JSON.stringify({
      tickets: selected.filteredTickets.length,
      activeLines: selected.activeItems.length,
      totals: computeDashboard(selected.filteredTickets),
      issues,
    }, null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
