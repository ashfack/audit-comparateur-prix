import { toStr, fmtDateFr, fmtEur } from './format.js';
import { sumMoney } from './calculations.js';

export function createUI(state) {
  let toastTimer;
  function showToast(message, isError = false) {
    const banner = document.getElementById("toastBanner");
    const icon = document.getElementById("toastIcon");
    const msg = document.getElementById("toastMessage");
    msg.textContent = toStr(message);
    icon.className = `h-2.5 w-2.5 rounded-full shrink-0 ${isError ? "bg-rose-400" : "bg-emerald-400"}`;
    banner.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => banner.classList.add("hidden"), 4200);
  }

  function showErrorBanner(title, detail, resetData = false) {
    document.getElementById("driveErrorTitle").textContent =
      toStr(title, "Impossible de charger les données depuis Google Drive");
    document.getElementById("driveErrorDetail").textContent = toStr(detail);
    document.getElementById("driveErrorBanner").classList.remove("hidden");
    if (resetData) {
      document.getElementById("activeScopeSummary").innerHTML =
        `Périmètre actif : <span class="font-semibold text-rose-700">Aucune donnée (erreur Drive)</span>`;
      document.getElementById("footerTotalsSummary").textContent = "Erreur de chargement Drive — aucun repli de secours.";
    }
  }

  function hideDriveError() {
    document.getElementById("driveErrorBanner").classList.add("hidden");
    document.getElementById("driveErrorDetail").textContent = "";
  }

  function updateHeaderAndFooterMetadata() {
    if (!state.data) return;
    const tickets = Array.isArray(state.data.tickets_history) ? state.data.tickets_history : [];
    const schema = toStr(state.data.schema_version, "3.3_STRICT_AUDIT_MASTER");
    document.getElementById("schemaBadge").textContent = schema;
    document.getElementById("footerSchemaVersion").textContent = schema;

    const dates = tickets.map((t) => toStr(t?.date).trim()).filter(Boolean).sort();
    const periodText = dates.length > 0 ? `${fmtDateFr(dates[0])} – ${fmtDateFr(dates[dates.length - 1])}` : "Aucune date";
    document.getElementById("subtitleInfo").textContent =
      `Source Google Drive • ${tickets.length} ticket(s) • ${periodText}`;

    const totalGross = sumMoney(tickets.map(t => t.gross_total));
    const totalDisc = sumMoney(tickets.map(t => t.discount_total));
    const totalNet = sumMoney(tickets.map(t => t.net_paid));
    const totalCash = sumMoney(tickets.map(t => t.loyalty_cashback));
    document.getElementById("footerTotalsSummary").textContent =
      `Données Drive : ${fmtEur(totalGross)} Brut • -${fmtEur(totalDisc)} Remises • ${fmtEur(totalNet)} Net TTC • ${fmtEur(totalCash)} Cagnotte`;
  }

  return { showToast, showErrorBanner, hideDriveError, updateHeaderAndFooterMetadata };
}
