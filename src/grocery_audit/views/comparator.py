"""Prix historiques et détail des observations d’un produit."""

import streamlit as st

from grocery_audit.analysis import compare_prices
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
        f"{len(products)} produit(s) · {sum(len(product['observations']) for product in products)} relevé(s)"
    )
    highlights = [product for product in products if len(product["observations"]) > 1][:3]
    for column, product in zip(st.columns(3), highlights):
        with column:
            st.metric(
                product["canonical_name"],
                f"{product['minPrice']:.3f} €/{'u' if product['unit'] == 'unit' else product['unit']}",
            )
            st.caption(
                f"Écart : {product['spreadPct']:.1f} % · Minimum chez {product['observations'][0]['store_brand']}"
            )
    table(
        [{**product, "count": len(product["observations"])} for product in products],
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
        choices = {f"{product['canonical_id']} · {product['unit']}": product for product in products}
        chosen = select("Détail des relevés", list(choices), "comparison_product")
        table(
            choices[chosen]["observations"],
            ["receipt_id", "purchase_date", "store_brand", "store_city", "raw_label", "unit_price"],
            "observations",
        )
