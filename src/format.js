export const toStr = (val, fallback = "") => {
  if (val === null || val === undefined) return fallback;
  return String(val);
};

export const toNum = (val, fallback = 0) => {
  if (val === null || val === undefined || val === "") return fallback;
  const n = Number(val);
  return Number.isFinite(n) ? n : fallback;
};

export const toLowerStr = (val) => toStr(val).toLowerCase();

export function matchesSearch(query, values) {
  const text = toLowerStr(query).trim();
  return !text || values.some(value => toLowerStr(value).includes(text));
}

export const getTicketShortBadge = (ticketId) => {
  const s = toStr(ticketId).trim();
  if (!s) return "?";
  const parts = s.split("-");
  return parts[parts.length - 1] || s;
};

export const escapeHtml = (val) =>
  toStr(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

export const fmtEur = (val) => new Intl.NumberFormat("fr-FR", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2
}).format(toNum(val, 0));

export const fmtUnitPrice = (val, unit) => {
  const u = toStr(unit, "unit");
  const suffix = u === "unit" || u === "u" ? "€/u" : `€/${u}`;
  return `${new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 3 }).format(toNum(val, 0))} ${suffix}`;
};

export const fmtDateFr = (isoDate) => {
  const s = toStr(isoDate).trim();
  if (!s || !s.includes("-")) return s;
  const parts = s.split("-");
  return parts.length >= 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : s;
};

// Shared presentation for product badges, chart colors and their legend.
export const TIER_STYLES = {
  NATIONAL: { label: 'NATIONAL (Marques)', color: '#2563eb', badge: 'bg-blue-50 text-blue-700 border-blue-200' },
  MDD: { label: 'MDD (Marques Distrib.)', color: '#059669', badge: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  ARTISANAL: { label: 'ARTISANAL (Boucherie/Boul.)', color: '#d97706', badge: 'bg-amber-50 text-amber-800 border-amber-200' },
  UNBRANDED: { label: 'UNBRANDED (Vrac / F&L)', color: '#64748b', badge: 'bg-slate-100 text-slate-700 border-slate-300' },
};

export const getTierBadgeClass = tier => TIER_STYLES[tier]?.badge ?? 'bg-slate-100 text-slate-700 border-slate-200';
