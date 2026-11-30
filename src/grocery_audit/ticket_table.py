"""Présentation HTML isolée des lignes d’un ticket."""

from html import escape

import streamlit as st

from grocery_audit.views.common import euro


def display(value):
    return escape(str(value if value is not None else ""), quote=True)


def quantity(value):
    return f"{value:g}".replace(".", ",")


def ticket_table(items):
    rows = []
    for item in items:
        unit = "u" if item["unit"] == "unit" else item["unit"]
        price = item["net_price_per_unit"]
        price_text = "—" if price is None else f"{price:.3f}".replace(".", ",") + " €/" + unit
        status = '<span class="audit-void">ANNULÉ</span>' if item["is_voided"] else ""
        brand_type = item["brand_type"]
        badge_class = {"ARTISANAL": "artisan", "MDD": "mdd", "NATIONAL": "national"}.get(brand_type, "other")
        bought = quantity(item["quantity"])
        total = quantity(item["total_quantity"])
        amount = f"{total} {display(unit)}"
        if item["quantity"] != item["total_quantity"]:
            amount += f'<span class="audit-subtle">{bought} acheté(s)</span>'
        rows.append(
            f'<tr class="{"audit-cancelled" if item["is_voided"] else ""}">'
            f'<td class="audit-number">{display(item["line_number"])}</td>'
            f'<td><span class="audit-label">{display(item["raw_label"])}</span>'
            f'<strong class="audit-product">{display(item["canonical_name"])}</strong>{status}</td>'
            f'<td>{display(item["category"])}<br><span class="audit-badge {badge_class}">'
            f"{display(brand_type)}</span></td>"
            f'<td class="audit-amount">{amount}</td>'
            f'<td class="audit-amount">{euro(item["gross_amount"])}</td>'
            f'<td class="audit-amount audit-discount">{euro(item["discount_amount"])}</td>'
            f'<td class="audit-amount audit-net">{euro(item["net_amount"])}</td>'
            f'<td class="audit-amount">{euro(item["loyalty_amount"])}</td>'
            f'<td class="audit-amount audit-price">{display(price_text)}</td></tr>'
        )
    st.html(
        '<div class="audit-table-wrap"><table class="audit-ticket-table">'
        '<thead><tr><th scope="col">#</th><th scope="col">Libellé caisse<br>Produit</th>'
        '<th scope="col">Catégorie<br>Gamme</th><th scope="col">Quantité totale</th>'
        '<th scope="col">Brut TTC</th><th scope="col">Déductions</th>'
        '<th scope="col">Net payé</th><th scope="col">Fidélité acquise</th>'
        '<th scope="col">Prix unitaire net</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )
