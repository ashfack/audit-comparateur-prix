"""Indicateurs, graphiques et synthèse par enseigne."""

from dataclasses import asdict

import altair as alt
import pandas as pd
import streamlit as st

from grocery_audit.analysis import dashboard, group_money, money_sum, summarize_stores
from grocery_audit.views.common import date_fr, euro, metric_cards, table


def dashboard_view(tickets, items):
    metrics = dashboard(tickets)
    cards = [
        ("Tickets chargés", str(metrics.total_tickets)),
        ("Brut avant remises", euro(metrics.total_gross)),
        ("Déductions déclarées", euro(metrics.total_discount)),
        ("Net payé TTC", euro(metrics.total_net)),
        ("Fidélité acquise", euro(metrics.total_cashback)),
        ("Net après fidélité acquise", euro(metrics.real_net_cost)),
    ]
    metric_cards(cards)
    st.caption(
        f"{len(items)} lignes actives · Panier net moyen : {euro(metrics.avg_net)} · Taux de déduction : {metrics.discount_rate:.2f} %"
    )
    st.caption("La fidélité acquise est un avantage futur. Les déductions peuvent inclure des annulations.")
    if not tickets:
        st.info("Aucun achat dans ce périmètre.")
        return
    stores = summarize_stores(tickets)
    for column, (title, rows, label, horizontal) in zip(
        st.columns(2),
        [
            (
                "Dépenses nettes par catégorie",
                group_money(items, "category", "net_amount"),
                "Catégorie",
                True,
            ),
            (
                "Dépenses nettes par enseigne",
                [(row.store, row.net) for row in stores],
                "Enseigne",
                False,
            ),
        ],
    ):
        with column:
            st.subheader(title)
            if rows:
                st.bar_chart(
                    pd.DataFrame(rows, columns=[label, "Net payé"]),
                    x=label,
                    y="Net payé",
                    horizontal=horizontal,
                )
            else:
                st.info("Aucune ligne active pour ce graphique.")
    timeline, tiers = st.columns(2)
    with timeline:
        st.subheader("Évolution des paniers")
        rows = [
            {
                "Passage": index,
                "Date": date_fr(ticket.receipt.purchase_date),
                "Enseigne": ticket.receipt.store_brand,
                "Net payé": ticket.totals.net,
                "Brut": ticket.totals.gross,
            }
            for index, ticket in enumerate(sorted(tickets, key=lambda row: row.receipt.purchase_date), 1)
        ]
        frame = pd.DataFrame(rows).melt(
            id_vars=["Passage", "Date", "Enseigne"], var_name="Série", value_name="Montant"
        )
        chart = (
            alt.Chart(frame)
            .mark_line(point=True)
            .encode(
                x="Passage:O",
                y="Montant:Q",
                color="Série:N",
                tooltip=["Date", "Enseigne", "Série", "Montant"],
            )
        )
        st.altair_chart(chart, width="stretch")
    with tiers:
        st.subheader("Ventilation par gamme")
        frame = pd.DataFrame(group_money(items, "brand_type", "net_amount"), columns=["Gamme", "Net payé"])
        if not frame.empty:
            chart = (
                alt.Chart(frame)
                .mark_arc(innerRadius=55)
                .encode(theta="Net payé:Q", color="Gamme:N", tooltip=["Gamme", "Net payé"])
            )
            st.altair_chart(chart, width="stretch")
        else:
            st.info("Aucune ligne active pour ce graphique.")
    st.subheader("Synthèse par enseigne")
    table(
        [{**asdict(row), "real": money_sum([row.net, -row.cashback])} for row in stores],
        ["store", "tickets", "lines", "gross", "discount", "net", "cashback", "real"],
        "stores",
    )
