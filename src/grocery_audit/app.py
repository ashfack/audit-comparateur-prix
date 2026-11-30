"""Composition de l’application Streamlit et gestion de la session."""

import json

import streamlit as st

from grocery_audit.analysis import select_data
from grocery_audit.config import APP_VERSION, SCHEMA_VERSION
from grocery_audit.source import export_csv, load_session
from grocery_audit.views import catalog_view, comparator_view, dashboard_view, filters_view, tickets_view


def main():
    st.set_page_config(page_title="Audit des courses", page_icon="🧾", layout="wide")
    st.title("Audit des courses et comparateur de prix")
    st.caption(f"Application {APP_VERSION} · Schéma {SCHEMA_VERSION} · Source unique : Google Apps Script")
    refresh = st.button("Actualiser Drive", key="refresh", type="primary")
    if refresh or "source_error" not in st.session_state:
        with st.spinner("Lecture et contrôle des données Drive…"):
            load_session(st.session_state)
    snapshot = st.session_state.get("snapshot")
    if not snapshot:
        st.error(st.session_state.get("source_error") or "Aucune donnée chargée.")
        st.button("Réessayer", on_click=lambda: st.session_state.pop("source_error", None))
        st.stop()
    data = snapshot["data"]
    dates = sorted(ticket["date"] for ticket in data["tickets_history"])
    source = snapshot["raw"].get("_fetch_log")
    source = source if isinstance(source, dict) else {}
    period = f"{dates[0]} → {dates[-1]}" if dates else "Aucune date"
    st.success(f"Drive OK · {len(data['tickets_history'])} tickets · {period}")
    st.caption(
        f"Dernière lecture : {st.session_state['loaded_at']} · Fichier : {source.get('matched_file_name', 'non communiqué par Apps Script')}"
    )
    if snapshot["issues"]:
        warnings = sum(issue["level"] == "warning" for issue in snapshot["issues"])
        with st.expander(
            f"Contrôles des données : {warnings} alerte(s), {len(snapshot['issues']) - warnings} information(s)"
        ):
            for issue in snapshot["issues"]:
                (st.warning if issue["level"] == "warning" else st.info)(issue["message"])
    selected = filters_view(data)
    tickets, items, basis = select_data(data, selected)
    st.caption(basis + " Les lignes annulées sont exclues des graphiques par produit et du comparateur.")
    exports = st.columns(2)
    exports[0].download_button(
        "Exporter CSV (périmètre filtré)",
        export_csv(items),
        "audit_tickets.csv",
        "text/csv",
        on_click="ignore",
    )
    exports[1].download_button(
        "Exporter le JSON source",
        json.dumps(snapshot["raw"], ensure_ascii=False, indent=2),
        "grocery_audit_master.json",
        "application/json",
        on_click="ignore",
    )
    tabs = st.tabs(["Tableau de bord", "Comparateur", "Tickets", "Catalogue et alias"])
    for tab, render, args in zip(
        tabs,
        [dashboard_view, comparator_view, tickets_view, catalog_view],
        [(tickets, items), (data, items), (tickets,), (data,)],
    ):
        with tab:
            render(*args)
