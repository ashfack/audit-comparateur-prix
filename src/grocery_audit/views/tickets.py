"""Recherche et détail des tickets, y compris les lignes annulées."""

import streamlit as st

from grocery_audit.analysis import matches
from grocery_audit.ticket_table import ticket_table
from grocery_audit.views.common import date_fr, euro, metric_cards


def tickets_view(tickets):
    search = st.text_input("Rechercher un ticket ou un article", key="ticket_search")

    def expand(value):
        st.session_state["expand_all"] = value
        st.session_state["expand_revision"] = st.session_state.get("expand_revision", 0) + 1

    left, right = st.columns(2)
    left.button("Tout déplier", on_click=expand, args=(True,))
    right.button("Tout replier", on_click=expand, args=(False,))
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
        st.info("Aucun ticket dans ce périmètre.")
    for ticket in visible:
        tid = ticket.receipt.receipt_id
        label = f"{date_fr(ticket.receipt.purchase_date)} · {ticket.receipt.store_brand} · {ticket.receipt.store_city} · {euro(ticket.totals.net)} · Ticket {tid}"
        with st.expander(
            label,
            expanded=st.session_state.get("expand_all", False),
            key=f"ticket_{tid}_{st.session_state.get('expand_revision', 0)}",
        ):
            metric_cards(
                [
                    (name, euro(getattr(ticket.totals, field)))
                    for field, name in (
                        ("gross", "Brut"),
                        ("discount", "Déductions"),
                        ("net", "Net payé"),
                        ("cashback", "Fidélité acquise"),
                    )
                ],
                columns=4,
            )
            if ticket.receipt.notes:
                st.text(ticket.receipt.notes)
            ticket_table(ticket.items)
