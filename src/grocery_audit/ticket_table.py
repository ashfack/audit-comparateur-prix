"""Présentation HTML isolée des lignes d’un ticket."""

from html import escape

import streamlit as st

from grocery_audit.views.common import euro
from grocery_audit.i18n import t


def display(value):
    return escape(str(value if value is not None else ""), quote=True)


def quantity(value):
    return f"{value:g}".replace(".", ",")


def ticket_table(items):
    rows = []
    for item in items:
        unit = "u" if item.unit == "unit" else item.unit
        price = item.net_price_per_unit
        price_text = "—" if price is None else f"{price:.3f}".replace(".", ",") + " €/" + unit
        status = f'<span class="audit-void">{t("tickets.voided")}</span>' if item.is_voided else ""
        brand_type = item.brand_type
        badge_class = {"ARTISANAL": "artisan", "MDD": "mdd", "NATIONAL": "national"}.get(brand_type, "other")
        bought = quantity(item.quantity)
        total = quantity(item.total_quantity)
        amount = f"{total} {display(unit)}"
        if item.quantity != item.total_quantity:
            amount += f'<span class="audit-subtle">{t("ui.purchased", count=bought)}</span>'
        rows.append(
            f'<tr class="{"audit-cancelled" if item.is_voided else ""}">'
            f'<td class="audit-number">{display(item.line_number)}</td>'
            f'<td><span class="audit-label">{display(item.raw_label)}</span>'
            f'<strong class="audit-product">{display(item.canonical_name)}</strong>{status}</td>'
            f'<td>{display(item.category)}<br><span class="audit-badge {badge_class}">'
            f"{display(brand_type)}</span></td>"
            f'<td class="audit-amount">{amount}</td>'
            f'<td class="audit-amount">{euro(item.gross_amount)}</td>'
            f'<td class="audit-amount audit-discount">{euro(item.discount_amount)}</td>'
            f'<td class="audit-amount audit-net">{euro(item.net_amount)}</td>'
            f'<td class="audit-amount">{euro(item.loyalty_amount)}</td>'
            f'<td class="audit-amount audit-price">{display(price_text)}</td></tr>'
        )
    st.html(
        '<div class="audit-table-wrap"><table class="audit-ticket-table">'
        f'<thead><tr><th scope="col">#</th><th scope="col">{t("ui.receipt_label_product")}</th>'
        f'<th scope="col">{t("ui.category_product_type")}</th>'
        f'<th scope="col" title="{display(t("help.total_quantity"))}">{t("ui.total_quantity")}</th>'
        f'<th scope="col">{t("ui.gross_incl_tax")}</th><th scope="col">{t("labels.deductions")}</th>'
        f'<th scope="col">{t("labels.net_paid")}</th><th scope="col">{t("labels.loyalty_earned")}</th>'
        f'<th scope="col">{t("ui.net_unit_price")}</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )
