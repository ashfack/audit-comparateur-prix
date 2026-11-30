"""Indicateurs, graphiques et synthèse par enseigne."""

from dataclasses import asdict

import altair as alt
import pandas as pd
import streamlit as st

from grocery_audit.i18n import t

from grocery_audit.analysis import dashboard, group_money, money_sum, summarize_stores
from grocery_audit.views.common import date_fr, euro, metric_cards, table


def dashboard_view(tickets, items):
    metrics = dashboard(tickets)
    cards = [
        (t("ui.receipts_loaded"), str(metrics.total_tickets)),
        (t("ui.gross_before_deductions"), euro(metrics.total_gross)),
        (t("ui.declared_deductions"), euro(metrics.total_discount)),
        (t("ui.net_paid_incl_tax"), euro(metrics.total_net)),
        (t("labels.loyalty_earned"), euro(metrics.total_cashback)),
        (t("ui.net_after_loyalty_earned"), euro(metrics.real_net_cost)),
    ]
    metric_cards(cards)
    st.caption(
        t(
            "dashboard.summary",
            count=len(items),
            average=euro(metrics.avg_net),
            rate=metrics.discount_rate,
        )
    )
    st.caption(t("dashboard.loyalty_explanation"))
    if not tickets:
        st.info(t("ui.no_purchases_match_these_filters"))
        return
    stores = summarize_stores(tickets)
    for column, (title, rows, label, horizontal) in zip(
        st.columns(2),
        [
            (
                "ui.net_spending_by_category",
                group_money(items, "category", "net_amount"),
                "labels.category",
                True,
            ),
            (
                "ui.net_spending_by_store",
                [(row.store, row.net) for row in stores],
                "labels.store",
                False,
            ),
        ],
    ):
        with column:
            st.subheader(t(title))
            if rows:
                st.bar_chart(
                    pd.DataFrame(rows, columns=[t(label), t("labels.net_paid")]),
                    x=t(label),
                    y=t("labels.net_paid"),
                    horizontal=horizontal,
                )
            else:
                st.info(t("ui.no_active_lines_for_this_chart"))
    timeline, tiers = st.columns(2)
    with timeline:
        st.subheader(t("ui.receipt_trends"))
        rows = [
            {
                "Passage": index,
                "Date": date_fr(ticket.receipt.purchase_date),
                "Enseigne": ticket.receipt.store_brand,
                t("labels.net_paid"): ticket.totals.net,
                t("labels.gross"): ticket.totals.gross,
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
                x=alt.X("Passage:O", title=t("ui.receipt_number")),
                y=alt.Y("Montant:Q", title=t("ui.amount")),
                color=alt.Color("Série:N", title=t("ui.series")),
                tooltip=[
                    alt.Tooltip("Date:N", title=t("labels.date")),
                    alt.Tooltip("Enseigne:N", title=t("labels.store")),
                    alt.Tooltip("Série:N", title=t("ui.series")),
                    alt.Tooltip("Montant:Q", title=t("ui.amount")),
                ],
            )
        )
        st.altair_chart(chart, width="stretch")
    with tiers:
        st.subheader(t("ui.breakdown_by_product_type"))
        frame = pd.DataFrame(group_money(items, "brand_type", "net_amount"), columns=["Gamme", "Net payé"])
        if not frame.empty:
            chart = (
                alt.Chart(frame)
                .mark_arc(innerRadius=55)
                .encode(
                    theta=alt.Theta("Net payé:Q", title=t("labels.net_paid")),
                    color=alt.Color("Gamme:N", title=t("labels.product_type")),
                    tooltip=[
                        alt.Tooltip("Gamme:N", title=t("labels.product_type")),
                        alt.Tooltip("Net payé:Q", title=t("labels.net_paid")),
                    ],
                )
            )
            st.altair_chart(chart, width="stretch")
        else:
            st.info(t("ui.no_active_lines_for_this_chart"))
    st.subheader(t("ui.store_summary"))
    table(
        [{**asdict(row), "real": money_sum([row.net, -row.cashback])} for row in stores],
        ["store", "tickets", "lines", "gross", "discount", "net", "cashback", "real"],
        "stores",
    )
