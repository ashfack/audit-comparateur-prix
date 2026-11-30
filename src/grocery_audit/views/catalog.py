"""Catalogue canonique et règles d’alias de caisse."""

from dataclasses import asdict, fields
import streamlit as st

from grocery_audit.i18n import t
from grocery_audit.analysis import matches
from grocery_audit.models import Master, ProductAlias
from grocery_audit.views.common import table


def catalog_view(data: Master):
    search = st.text_input(t("ui.search_catalogue"), key="catalog_search")
    products = []
    for cid, product in data.products.items():
        alias = data.product_aliases.get(cid)
        labels = list(alias.raw_aliases) if alias else list(product.raw_aliases)
        if matches(
            search,
            [
                product.canonical_id,
                product.group_id,
                product.canonical_name,
                product.brand,
                product.category,
                *labels,
            ],
        ):
            products.append({**asdict(product), "raw_aliases": labels})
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
    with st.expander(t("ui.alias_rules", count=len(data.product_aliases))):
        table(
            [asdict(alias) for alias in data.product_aliases.values()],
            [field.name for field in fields(ProductAlias)],
            "aliases",
        )
