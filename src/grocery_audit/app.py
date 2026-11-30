"""Composition de l’application Streamlit et gestion de la session."""

import streamlit as st

from grocery_audit.i18n import render_message, t

from grocery_audit.analysis import select_data
from grocery_audit.config import APP_VERSION, SCHEMA_VERSION
from grocery_audit.source import load_session
from grocery_audit.style import apply_style
from grocery_audit.views.catalog import catalog_view
from grocery_audit.views.comparator import comparator_view
from grocery_audit.views.dashboard import dashboard_view
from grocery_audit.views.filters import filters_view
from grocery_audit.views.tickets import tickets_view
from grocery_audit.views.scanner import scanner_view


def main():
    st.set_page_config(page_title=t("ui.grocery_audit"), page_icon="🧾", layout="wide")
    st.sidebar.selectbox(
        "Langue / Language", ["fr", "en"], format_func={"fr": "Français", "en": "English"}.get, key="language"
    )
    apply_style()
    with st.container(key="audit-header"):
        st.title(t("ui.grocery_audit_and_price_comparison"))
        st.caption(
            t(
                "ui.application_schema_source_google_apps_script",
                version=APP_VERSION,
                schema=SCHEMA_VERSION,
            )
        )
        refresh = st.button(t("ui.refresh_drive"), key="refresh", type="primary")
    snapshot = st.session_state.get("snapshot")
    if snapshot and getattr(snapshot["data"], "schema_version", None) != SCHEMA_VERSION:
        st.session_state.pop("source_error", None)
    if refresh or "source_error" not in st.session_state:
        with st.spinner(t("ui.loading_and_checking_drive_data")):
            load_session(st.session_state)
    snapshot = st.session_state.get("snapshot")
    if not snapshot:
        error_translation = st.session_state.get("source_error_translation")
        error_text = (
            render_message(**error_translation)
            if error_translation
            else st.session_state["source_error"]
            if st.session_state.get("source_error")
            else t("ui.no_data_loaded")
        )
        st.error(error_text)
        st.button(t("ui.retry"), on_click=lambda: st.session_state.pop("source_error", None))
        st.stop()
    data = snapshot["data"]
    dates = sorted(ticket.purchase_date for ticket in data.receipts)
    period = f"{dates[0]} → {dates[-1]}" if dates else t("ui.no_dates")
    st.success(t("ui.drive_ok_receipts", count=len(data.receipts), period=period))
    st.caption(
        t(
            "ui.last_loaded_file",
            time=st.session_state["loaded_at"],
            filename=data.source_filename or t("ui.not_provided_by_apps_script"),
        )
    )
    if snapshot["issues"]:
        warnings = sum(issue["level"] == "warning" for issue in snapshot["issues"])
        with st.expander(
            t(
                "ui.data_checks",
                warnings=warnings,
                infos=len(snapshot["issues"]) - warnings,
            )
        ):
            for issue in snapshot["issues"]:
                (st.warning if issue["level"] == "warning" else st.info)(
                    render_message(issue["template"], issue["params"])
                    if "template" in issue
                    else issue["message"]
                )
    selected = filters_view(data)
    tickets, items, basis = select_data(data, selected)
    st.caption(t(basis) + t("ui.voided_lines_excluded"))
    tabs = st.tabs(
        [
            t("ui.dashboard"),
            t("ui.price_comparison"),
            t("ui.receipts"),
            t("ui.catalogue_and_aliases"),
            t("ui.scan_ticket"),
        ]
    )
    for tab, render, args in zip(
        tabs,
        [dashboard_view, comparator_view, tickets_view, catalog_view, scanner_view],
        [(tickets, items), (data, items), (tickets,), (data,), (data,)],
    ):
        with tab:
            render(*args)
