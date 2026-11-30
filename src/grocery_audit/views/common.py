"""Formats, sélecteur synchronisé et rendu de tableaux/cartes partagés."""

from datetime import date

import pandas as pd
import streamlit as st

from grocery_audit.i18n import t

LABELS = {
    "receipt_id": "labels.receipt",
    "purchase_date": "labels.date",
    "store_brand": "labels.store",
    "store_city": "ui.city",
    "line_number": "#",
    "raw_label": "ui.receipt_label",
    "canonical_id": "ui.product_id",
    "canonical_name": "ui.product",
    "group_id": "ui.group",
    "category": "labels.category",
    "brand_type": "labels.product_type",
    "quantity": "ui.quantity_purchased",
    "total_quantity": "ui.total_quantity",
    "unit": "labels.unit",
    "line_status": "ui.status",
    "gross_amount": "ui.gross_incl_tax",
    "discount_amount": "ui.discount",
    "net_amount": "labels.net_paid",
    "loyalty_amount": "labels.loyalty_earned",
    "net_price_per_unit": "ui.net_unit_price",
    "minPrice": "ui.minimum_price",
    "maxPrice": "ui.maximum_price",
    "spreadPct": "ui.spread",
    "count": "ui.observations",
    "distinctStores": "ui.stores",
    "unit_price": "ui.unit_price",
    "store": "labels.store",
    "tickets": "ui.receipts",
    "lines": "ui.items",
    "gross": "ui.gross_incl_tax",
    "discount": "labels.deductions",
    "net": "labels.net_paid",
    "cashback": "labels.loyalty_earned",
    "real": "ui.net_after_loyalty",
    "brand": "ui.brand",
    "quantity_per_item": "ui.quantity_per_item",
    "raw_aliases": "ui.receipt_aliases",
    "reason": "ui.reason",
    "description": "labels.description",
}


MONEY_FIELDS = {
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "gross",
    "discount",
    "net",
    "cashback",
    "real",
}


PRICE_FIELDS = {"net_price_per_unit", "unit_price", "minPrice", "maxPrice"}


QUANTITY_HELP = {
    "quantity": "help.quantity_purchased",
    "total_quantity": "help.total_quantity",
    "quantity_per_item": "help.quantity_per_item",
}


COLUMN_FORMATS = {
    **dict.fromkeys(MONEY_FIELDS, "%.2f €"),
    **dict.fromkeys(PRICE_FIELDS, "%.3f €"),
    "spreadPct": "%.1f %%",
}


def euro(value):
    return f"{value:,.2f} €".replace(",", "\u202f").replace(".", ",")


def date_fr(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def select(label, options, key, formatter=str):
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]
    return st.selectbox(label, options, key=key, format_func=formatter)


def table(rows, fields, key):
    if not rows:
        st.info(t("ui.no_data_matches_these_filters"))
        return
    columns = {}
    for field in fields:
        label = t(LABELS.get(field, field))
        fmt = COLUMN_FORMATS.get(field)
        help_key = QUANTITY_HELP.get(field)
        columns[field] = (
            st.column_config.NumberColumn(label, format=fmt, help=t(help_key) if help_key else None)
            if fmt or help_key
            else label
        )
    frame = pd.DataFrame(rows).reindex(columns=fields)
    if "raw_aliases" in frame:
        frame["raw_aliases"] = frame["raw_aliases"].map(
            lambda value: list(value) if isinstance(value, (list, tuple)) else []
        )
    if "unit" in frame:
        frame["unit"] = frame["unit"].replace("unit", "u")
    st.dataframe(frame, column_config=columns, hide_index=True, width="stretch", key=key)


def metric_cards(cards, columns=3):
    """Affiche des couples (libellé, valeur) en rangées de largeur fixe."""
    for start in range(0, len(cards), columns):
        for column, (label, value) in zip(st.columns(columns), cards[start : start + columns]):
            column.metric(label, value)
