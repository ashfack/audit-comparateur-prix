"""Catalogue canonique et règles d’alias de caisse."""

import streamlit as st

from grocery_audit.analysis import matches
from grocery_audit.views.common import table


def catalog_view(data):
    search = st.text_input("Rechercher dans le catalogue", key="catalog_search")
    catalog = [
        {
            **product,
            "raw_aliases": data["product_aliases"]
            .get(cid, {})
            .get("raw_aliases", product.get("raw_aliases", [])),
        }
        for cid, product in data["products"].items()
    ]
    products = [
        product
        for product in catalog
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
            "brand_type",
            "category",
            "unit",
            "quantity_per_item",
            "raw_aliases",
        ],
        "catalog",
    )
    with st.expander(f"Règles d’alias : {len(data['product_aliases'])}"):
        table(
            list(data["product_aliases"].values()),
            ["canonical_id", "reason", "raw_aliases"],
            "aliases",
        )
