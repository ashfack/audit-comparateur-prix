"""Catalogue canonique et règles d’alias de caisse."""

import streamlit as st

from grocery_audit.analysis import matches
from grocery_audit.views.common import table


def catalog_view(data):
    search = st.text_input("Rechercher dans le catalogue", key="catalog_search")
    products = [
        product
        for product in data["products_catalog"]
        if matches(
            search,
            [
                *[
                    product.get(field)
                    for field in ("canonical_id", "group_id", "canonical_name", "brand", "category")
                ],
                *(product.get("raw_aliases") if isinstance(product.get("raw_aliases"), list) else []),
            ],
        )
    ]
    table(
        products,
        [
            "canonical_id",
            "group_id",
            "canonical_name",
            "brand",
            "tier",
            "category",
            "default_unit",
            "unit_volume_or_weight",
            "raw_aliases",
        ],
        "catalog",
    )
    with st.expander(f"Règles d’alias : {len(data['alias_mappings'])}"):
        table(
            data["alias_mappings"],
            ["mapping_id", "canonical_id", "reason", "description", "raw_aliases"],
            "aliases",
        )
