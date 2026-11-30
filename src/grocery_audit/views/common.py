"""Formats, sélecteur synchronisé et rendu de tableaux/cartes partagés."""

from datetime import date

import pandas as pd
import streamlit as st

LABELS = {
    "receipt_id": "Ticket",
    "purchase_date": "Date",
    "store_brand": "Enseigne",
    "store_city": "Ville",
    "line_number": "#",
    "raw_label": "Libellé caisse",
    "canonical_id": "Identifiant produit",
    "canonical_name": "Produit",
    "group_id": "Groupe",
    "category": "Catégorie",
    "brand_type": "Gamme",
    "quantity": "Quantité achetée",
    "total_quantity": "Quantité totale",
    "unit": "Unité",
    "line_status": "Statut",
    "gross_amount": "Brut TTC",
    "discount_amount": "Remise",
    "net_amount": "Net payé",
    "loyalty_amount": "Fidélité acquise",
    "net_price_per_unit": "Prix unitaire net",
    "minPrice": "Prix minimum",
    "maxPrice": "Prix maximum",
    "spreadPct": "Écart (%)",
    "count": "Relevés",
    "distinctStores": "Enseignes",
    "unit_price": "Prix unitaire",
    "store": "Enseigne",
    "tickets": "Tickets",
    "lines": "Articles",
    "gross": "Brut TTC",
    "discount": "Déductions",
    "net": "Net payé",
    "cashback": "Fidélité acquise",
    "real": "Net après fidélité",
    "brand": "Marque",
    "quantity_per_item": "Quantité par article",
    "raw_aliases": "Alias de caisse",
    "reason": "Motif",
    "description": "Description",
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
        st.info("Aucune donnée dans ce périmètre.")
        return
    columns = {}
    for field in fields:
        label = LABELS.get(field, field)
        fmt = COLUMN_FORMATS.get(field)
        columns[field] = st.column_config.NumberColumn(label, format=fmt) if fmt else label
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
