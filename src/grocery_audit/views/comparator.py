"""Prix historiques et détail des observations d’un produit."""

from dataclasses import asdict, fields

import streamlit as st

from grocery_audit.analysis import compare_prices
from grocery_audit.models import Observation
from grocery_audit.views.common import select, table


def comparator_view(data, items):
    st.caption(
        "Observations historiques par ligne : une promotion peut donner plusieurs prix dans un même ticket."
    )
    mode = st.radio(
        "Prix comparé",
        ["net", "effective", "gross"],
        horizontal=True,
        key="price_mode",
        format_func={"net": "Net payé", "effective": "Après fidélité acquise", "gross": "Brut"}.get,
    )
    search = st.text_input("Rechercher un produit, un groupe ou une enseigne", key="comparison_search")
    unit = st.selectbox(
        "Unité",
        ["ALL", "kg", "L", "unit"],
        key="comparison_unit",
        format_func={"ALL": "Toutes", "kg": "€/kg", "L": "€/L", "unit": "€/u"}.get,
    )
    only_multi = st.checkbox("Plusieurs achats uniquement", key="only_multi")
    products = compare_prices(data, items, mode=mode, unit=unit, only_multi=only_multi, search=search)
    st.caption(
        f"{len(products)} produit(s) · {sum(len(product.observations) for product in products)} relevé(s)"
    )
    highlights = [product for product in products if len(product.observations) > 1][:3]
    for column, product in zip(st.columns(3), highlights):
        with column:
            st.metric(
                product.canonical_name,
                f"{product.min_price:.3f} €/{'u' if product.unit == 'unit' else product.unit}",
            )
            st.caption(
                f"Écart : {product.spread_pct:.1f} % · Minimum chez {product.observations[0].store_brand}"
            )
    table(
        [
            {
                **asdict(product),
                "minPrice": product.min_price,
                "maxPrice": product.max_price,
                "spreadPct": product.spread_pct,
                "distinctStores": product.distinct_stores,
                "count": len(product.observations),
            }
            for product in products
        ],
        [
            "canonical_name",
            "canonical_id",
            "group_id",
            "category",
            "brand_type",
            "unit",
            "count",
            "distinctStores",
            "minPrice",
            "maxPrice",
            "spreadPct",
        ],
        "comparison",
    )
    if products:
        choices = {f"{product.canonical_id} · {product.unit}": product for product in products}
        chosen = select("Détail des relevés", list(choices), "comparison_product")
        table(
            [asdict(row) for row in choices[chosen].observations],
            [field.name for field in fields(Observation)],
            "observations",
        )
