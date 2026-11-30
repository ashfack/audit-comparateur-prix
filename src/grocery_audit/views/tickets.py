"""Recherche et détail des tickets, y compris les lignes annulées."""

import streamlit as st

from grocery_audit.analysis import matches
from grocery_audit.views.common import date_fr, euro, metric_cards, table

ITEM_FIELDS = [
    "line_number",
    "line_status",
    "raw_label",
    "canonical_name",
    "category",
    "brand_type",
    "quantity",
    "total_quantity",
    "unit",
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "net_price_per_unit",
]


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
                ticket["receipt_id"],
                ticket["store_brand"],
                ticket["store_city"],
                ticket["purchase_date"],
                date_fr(ticket["purchase_date"]),
                *[
                    value
                    for item in ticket["filtered_items"]
                    for value in (item["raw_label"], item["canonical_name"])
                ],
            ],
        )
    ]
    if not visible:
        st.info("Aucun ticket dans ce périmètre.")
    for ticket in visible:
        tid = ticket["receipt_id"]
        label = f"{date_fr(ticket['purchase_date'])} · {ticket['store_brand']} · {ticket['store_city']} · {euro(ticket['filtered_net'])} · Ticket {tid}"
        with st.expander(
            label,
            expanded=st.session_state.get("expand_all", False),
            key=f"ticket_{tid}_{st.session_state.get('expand_revision', 0)}",
        ):
            metric_cards(
                [
                    (name, euro(ticket[f"filtered_{field}"]))
                    for field, name in (
                        ("gross", "Brut"),
                        ("discount", "Déductions"),
                        ("net", "Net payé"),
                        ("cashback", "Fidélité acquise"),
                    )
                ],
                columns=4,
            )
            if ticket.get("notes"):
                st.text(ticket["notes"])
            rows = [
                {**item, "line_status": "ANNULÉ" if item["is_voided"] else "Actif"}
                for item in ticket["filtered_items"]
            ]
            table(rows, ITEM_FIELDS, "items_" + tid)
