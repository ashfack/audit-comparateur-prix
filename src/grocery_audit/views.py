"""Quatre vues natives Streamlit ; les calculs restent dans analysis.py."""

from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from grocery_audit.analysis import (
    compare_prices,
    dashboard,
    filter_choices,
    group_money,
    matches,
    money_sum,
    summarize_stores,
)

FILTERS = {"store": "Enseigne", "month": "Mois", "category": "Catégorie", "tier": "Gamme"}
LABELS = {
    "ticket_id": "Ticket",
    "date": "Date",
    "store_brand": "Enseigne",
    "store_city": "Ville",
    "line_no": "#",
    "raw_label": "Libellé caisse",
    "canonical_id": "Identifiant produit",
    "canonical_name": "Produit",
    "group_id": "Groupe",
    "category": "Catégorie",
    "tier": "Gamme",
    "qty": "Quantité achetée",
    "norm_qty": "Quantité totale",
    "unit": "Unité",
    "line_status": "Statut",
    "gross_amount": "Brut TTC",
    "discount_amount": "Remise",
    "net_amount": "Net payé",
    "loyalty_amount": "Fidélité acquise",
    "normalized_unit_price_ttc": "Prix unitaire net",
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
    "default_unit": "Unité standard",
    "unit_volume_or_weight": "Contenance par article",
    "raw_aliases": "Alias de caisse",
    "mapping_id": "Règle",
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
PRICE_FIELDS = {"normalized_unit_price_ttc", "unit_price", "minPrice", "maxPrice"}
ITEM_FIELDS = [
    "line_no",
    "line_status",
    "raw_label",
    "canonical_name",
    "category",
    "tier",
    "qty",
    "norm_qty",
    "unit",
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "normalized_unit_price_ttc",
]


def euro(value):
    return f"{value:,.2f} €".replace(",", "\u202f").replace(".", ",")


def date_fr(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def select(label, options, key, formatter=str):
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]
    return st.selectbox(label, options, key=key, format_func=formatter)


def filters_view(data):
    def reset():
        for field in FILTERS:
            st.session_state.pop("filter_" + field, None)

    st.sidebar.header("Périmètre")
    st.sidebar.button("Réinitialiser les filtres", on_click=reset)
    choices, selected = filter_choices(data), {}
    with st.sidebar:
        for field, label in FILTERS.items():

            def formatter(value, is_month=field == "month"):
                if value == "ALL":
                    return "Tous"
                return f"{value[5:7]}/{value[:4]}" if is_month else value

            selected[field] = select(label, ["ALL", *choices[field]], "filter_" + field, formatter)
    return selected


def table(rows, fields, key):
    if not rows:
        st.info("Aucune donnée dans ce périmètre.")
        return
    columns = {}
    for field in fields:
        label = LABELS.get(field, field)
        if field in MONEY_FIELDS | PRICE_FIELDS | {"spreadPct"}:
            fmt = "%.2f €" if field in MONEY_FIELDS else "%.3f €" if field in PRICE_FIELDS else "%.1f %%"
            columns[field] = st.column_config.NumberColumn(label, format=fmt)
        else:
            columns[field] = label
    frame = pd.DataFrame(rows).reindex(columns=fields)
    if "raw_aliases" in frame:
        frame["raw_aliases"] = frame["raw_aliases"].map(
            lambda value: value if isinstance(value, list) else []
        )
    if "unit" in frame:
        frame["unit"] = frame["unit"].replace("unit", "u")
    st.dataframe(frame, column_config=columns, hide_index=True, width="stretch", key=key)


def dashboard_view(tickets, items):
    metrics = dashboard(tickets)
    cards = [
        ("Tickets chargés", str(metrics["totalTickets"])),
        ("Brut avant remises", euro(metrics["totalGross"])),
        ("Déductions déclarées", euro(metrics["totalDiscount"])),
        ("Net payé TTC", euro(metrics["totalNet"])),
        ("Fidélité acquise", euro(metrics["totalCashback"])),
        ("Net après fidélité acquise", euro(metrics["realNetCost"])),
    ]
    for column, (label, value) in zip(st.columns(3), cards[:3]):
        column.metric(label, value)
    for column, (label, value) in zip(st.columns(3), cards[3:]):
        column.metric(label, value)
    st.caption(
        f"{len(items)} lignes actives · Panier net moyen : {euro(metrics['avgNet'])} · Taux de déduction : {metrics['discountRate']:.2f} %"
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
                [(row["store"], row["net"]) for row in stores],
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
                "Date": date_fr(ticket["date"]),
                "Enseigne": ticket["store_brand"],
                "Net payé": ticket["filtered_net"],
                "Brut": ticket["filtered_gross"],
            }
            for index, ticket in enumerate(sorted(tickets, key=lambda row: row["date"]), 1)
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
        frame = pd.DataFrame(group_money(items, "tier", "net_amount"), columns=["Gamme", "Net payé"])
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
        [{**row, "real": money_sum([row["net"], -row["cashback"]])} for row in stores],
        ["store", "tickets", "lines", "gross", "discount", "net", "cashback", "real"],
        "stores",
    )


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
            "tier",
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
            ["ticket_id", "date", "store_brand", "store_city", "raw_label", "unit_price"],
            "observations",
        )


def tickets_view(tickets):
    search = st.text_input("Rechercher un ticket ou un article", key="ticket_search")

    def expand(value):
        st.session_state["expand_all"] = value
        st.session_state["expand_revision"] = st.session_state.get("expand_revision", 0) + 1

    left, right = st.columns(2)
    left.button("Tout déplier", on_click=expand, args=(True,))
    right.button("Tout replier", on_click=expand, args=(False,))
    visible = [
        ticket
        for ticket in tickets
        if matches(
            search,
            [
                ticket["ticket_id"],
                ticket["store_brand"],
                ticket["store_city"],
                ticket["date"],
                date_fr(ticket["date"]),
                *[
                    value
                    for item in ticket["filtered_items"]
                    for value in (item["raw_label"], item["canonical_name"])
                ],
            ],
        )
    ]
    if not visible:
        st.info("Aucun ticket dans ce périmètre.")
    for ticket in visible:
        tid = ticket["ticket_id"]
        label = f"{date_fr(ticket['date'])} · {ticket['store_brand']} · {ticket['store_city']} · {euro(ticket['filtered_net'])} · Ticket {tid}"
        with st.expander(
            label,
            expanded=st.session_state.get("expand_all", False),
            key=f"ticket_{tid}_{st.session_state.get('expand_revision', 0)}",
        ):
            for column, (field, name) in zip(
                st.columns(4),
                [
                    ("gross", "Brut"),
                    ("discount", "Déductions"),
                    ("net", "Net payé"),
                    ("cashback", "Fidélité acquise"),
                ],
            ):
                column.metric(name, euro(ticket[f"filtered_{field}"]))
            if ticket.get("notes"):
                st.text(ticket["notes"])
            rows = [
                {**item, "line_status": "ANNULÉ" if item["is_voided"] else "Actif"}
                for item in ticket["filtered_items"]
            ]
            table(rows, ITEM_FIELDS, "items_" + tid)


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
