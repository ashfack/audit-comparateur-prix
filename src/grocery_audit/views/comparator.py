"""Prix historiques et détail des observations d’un produit."""

from dataclasses import asdict, fields

import streamlit as st

from grocery_audit.i18n import t

from grocery_audit.analysis import compare_prices
from grocery_audit.models import Observation
from grocery_audit.views.common import select, table


def comparator_view(data, items):
    st.caption(t("comparator.observation_explanation"))
    mode = st.radio(
        t("ui.price_mode"),
        ["net", "effective", "gross"],
        horizontal=True,
        key="price_mode",
        format_func={
            key: t(label)
            for key, label in {
                "net": "labels.net_paid",
                "effective": "ui.after_loyalty_earned",
                "gross": "labels.gross",
            }.items()
        }.get,
    )
    search = st.text_input(t("ui.search_for_a_product_group_or_store"), key="comparison_search")
    unit = st.selectbox(
        t("labels.unit"),
        ["ALL", "kg", "L", "unit"],
        key="comparison_unit",
        format_func={"ALL": t("comparator.all_units"), "kg": "€/kg", "L": "€/L", "unit": "€/u"}.get,
    )
    only_multi = st.checkbox(t("ui.multiple_purchases_only"), key="only_multi")
    products = compare_prices(data, items, mode=mode, unit=unit, only_multi=only_multi, search=search)
    st.caption(
        t(
            "comparator.observation_count",
            products=len(products),
            observations=sum(len(product.observations) for product in products),
        )
    )
    highlights = [product for product in products if len(product.observations) > 1][:3]
    for column, product in zip(st.columns(3), highlights):
        with column:
            st.metric(
                product.canonical_name,
                f"{product.min_price:.3f} €/{'u' if product.unit == 'unit' else product.unit}",
            )
            st.caption(
                t(
                    "ui.spread_lowest_at",
                    spread=product.spread_pct,
                    store=product.observations[0].store_brand,
                )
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
        chosen = select(t("ui.observation_details"), list(choices), "comparison_product")
        table(
            [asdict(row) for row in choices[chosen].observations],
            [field.name for field in fields(Observation)],
            "observations",
        )
