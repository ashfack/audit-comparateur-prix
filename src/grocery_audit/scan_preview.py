"""Prévisualisation v4 explicite : aucune écriture, aucune valeur inventée."""

import math
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def as_number(value):
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        result = float(str(value).replace(",", "."))
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def make_preview(store, city, date_text, totals, rows, selected, new_products, data):
    problems = set()
    try:
        if date.fromisoformat(date_text).isoformat() != date_text:
            raise ValueError()
    except (ValueError, TypeError):
        problems.add("scan.invalid_date")
    if not store or not city:
        problems.add("scan.missing_store")
    if len(rows) != len(selected):
        problems.add("scan.match_rows")
    products = {}
    items = []
    for i, row in enumerate(rows):
        if not bool(row.get("include", True)):
            continue
        choice = selected[i] if i < len(selected) else ""
        product = new_products.get(i) if choice == "__new__" else None
        if choice == "__new__":
            if not product or not re.fullmatch(r"[A-Z0-9]+(?:_[A-Z0-9]+)*", product.get("canonical_id", "")):
                problems.add("scan.invalid_product")
            elif any(
                not product.get(key)
                for key in (
                    "canonical_name",
                    "group_id",
                    "category",
                    "brand_type",
                    "unit",
                    "quantity_per_item",
                )
            ):
                problems.add("scan.invalid_product")
            elif product["canonical_id"] in data.products or product["canonical_id"] in products:
                problems.add("scan.duplicate_product")
            else:
                products[product["canonical_id"]] = product
            cid = product.get("canonical_id") if product else None
        else:
            cid = choice or None
            if cid not in data.products:
                problems.add("scan.choose_product")
        number_fields = (
            "quantity",
            "total_quantity",
            "gross_amount",
            "discount_amount",
            "net_amount",
            "loyalty_amount",
        )
        values = {field: as_number(row.get(field)) for field in number_fields}
        unit = str(row.get("unit") or "")
        if any(value is None for value in values.values()) or unit not in ("kg", "L", "unit"):
            problems.add("scan.missing_line_fields")
        if (
            values["quantity"] is not None
            and values["quantity"] <= 0
            or values["total_quantity"] is not None
            and values["total_quantity"] <= 0
        ):
            problems.add("scan.missing_line_fields")
        label = row.get("raw_label")
        if not isinstance(label, str) or not label.strip():
            problems.add("scan.missing_label")
        expected_product = product if choice == "__new__" else data.products.get(cid)
        expected_unit = (
            expected_product.get("unit")
            if isinstance(expected_product, dict)
            else expected_product.unit
            if expected_product
            else None
        )
        if unit and expected_unit and unit != expected_unit:
            problems.add("scan.unit_mismatch")
        if all(values[key] is not None for key in ("gross_amount", "discount_amount", "net_amount")):
            if (
                abs(
                    cents(values["gross_amount"])
                    - cents(values["discount_amount"])
                    - cents(values["net_amount"])
                )
                > 1
            ):
                problems.add("scan.amount_mismatch")
        quantity, total_quantity = values["quantity"], values["total_quantity"]
        gross, net = values["gross_amount"], values["net_amount"]
        items.append(
            {
                "line_number": len(items) + 1,
                "raw_label": str(row.get("raw_label") or ""),
                "canonical_id": cid,
                "quantity": quantity,
                "total_quantity": total_quantity,
                "unit": unit or None,
                "gross_price_per_item": gross / quantity if gross is not None and quantity else None,
                "gross_amount": gross,
                "discount_amount": values["discount_amount"],
                "net_amount": net,
                "loyalty_amount": values["loyalty_amount"],
                "is_voided": bool(row.get("is_voided", False)),
                "net_price_per_unit": net / total_quantity if net is not None and total_quantity else None,
            }
        )
    if not items:
        problems.add("scan.no_lines")
    amounts = {key: as_number(value) for key, value in totals.items()}
    if any(value is None for value in amounts.values()):
        problems.add("scan.missing_totals")
    if all(amounts.get(key) is not None for key in ("gross_amount", "discount_amount", "net_amount")):
        if (
            abs(
                cents(amounts["gross_amount"])
                - cents(amounts["discount_amount"])
                - cents(amounts["net_amount"])
            )
            > 1
        ):
            problems.add("scan.amount_mismatch")
    receipt_id = totals.get("receipt_id")
    receipt_id = as_number(receipt_id)
    if receipt_id is None or not receipt_id.is_integer() or receipt_id < 1:
        receipt_id = None
        problems.add("scan.missing_receipt_id")
    else:
        receipt_id = int(receipt_id)
        if any(t.receipt_id == str(receipt_id) for t in data.receipts):
            problems.add("scan.duplicate_receipt_id")
    receipt = {
        "receipt_id": receipt_id,
        "store_brand": store or None,
        "store_city": city or None,
        "purchase_date": date_text or None,
        "gross_amount": amounts.get("gross_amount"),
        "discount_amount": amounts.get("discount_amount"),
        "net_amount": amounts.get("net_amount"),
        "loyalty_amount": amounts.get("loyalty_amount"),
        "status": "DRAFT",
        "items": items,
    }
    return {"receipt": receipt, "new_products": products}, sorted(problems)
