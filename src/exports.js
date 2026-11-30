const CSV_HEADERS = [
  'ticket_id', 'date', 'store_brand', 'store_city', 'line_no', 'raw_label',
  'canonical_id', 'canonical_name', 'category', 'tier', 'norm_qty', 'unit',
  'gross_amount', 'discount_amount', 'net_amount', 'loyalty_amount', 'normalized_unit_price_ttc',
];

export function createCsv(items) {
  const cell = value => {
    let text = String(value ?? '');
    // Spreadsheet programs can execute formulas even inside a quoted CSV cell.
    if (typeof value === 'string' && /^[\s]*[=+@-]/.test(text)) text = "'" + text;
    return '"' + text.replace(/"/g, '""') + '"';
  };
  return '\uFEFF' + [CSV_HEADERS.join(';'), ...items.map(item => CSV_HEADERS.map(key => cell(item[key])).join(';'))].join('\r\n');
}

export function downloadFile(contents, filename, type) {
  const url = URL.createObjectURL(new Blob([contents], { type }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  // Give the embedded browser time to begin its download before releasing the URL.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
