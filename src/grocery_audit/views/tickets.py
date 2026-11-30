"""Recherche et détail des tickets, y compris les lignes annulées."""

import streamlit as st

from grocery_audit.i18n import t

from grocery_audit.analysis import matches
from grocery_audit.ticket_table import ticket_table
from grocery_audit.views.common import date_fr, euro, metric_cards


def tickets_view(tickets):
    search = st.text_input(t("ui.search_receipts_or_items"), key="ticket_search")

    def expand(value):
        st.session_state["expand_all"] = value
        st.session_state["expand_revision"] = st.session_state.get("expand_revision", 0) + 1

    left, right = st.columns(2)
    left.button(t("ui.expand_all"), on_click=expand, args=(True,))
    right.button(t("ui.collapse_all"), on_click=expand, args=(False,))
    visible = [
        ticket
        for ticket in tickets
        if matches(
            search,
            [
                ticket.receipt.receipt_id,
                ticket.receipt.store_brand,
                ticket.receipt.store_city,
                ticket.receipt.purchase_date,
                date_fr(ticket.receipt.purchase_date),
                *[value for item in ticket.items for value in (item.raw_label, item.canonical_name)],
            ],
        )
    ]
    if not visible:
        st.info(t("ui.no_receipts_match_these_filters"))
    for ticket in visible:
        tid = ticket.receipt.receipt_id
        label = f"{date_fr(ticket.receipt.purchase_date)} · {ticket.receipt.store_brand} · {ticket.receipt.store_city} · {euro(ticket.totals.net)} · {t('labels.receipt')} {tid}"
        with st.expander(
            label,
            expanded=st.session_state.get("expand_all", False),
            key=f"ticket_{tid}_{st.session_state.get('expand_revision', 0)}",
        ):
            metric_cards(
                [
                    (t(name), euro(getattr(ticket.totals, field)))
                    for field, name in (
                        ("gross", "labels.gross"),
                        ("discount", "labels.deductions"),
                        ("net", "labels.net_paid"),
                        ("cashback", "labels.loyalty_earned"),
                    )
                ],
                columns=4,
            )
            if ticket.receipt.notes:
                st.text(ticket.receipt.notes)
            ticket_table(ticket.items)
