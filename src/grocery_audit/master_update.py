"""Construit un master v4 à partir du JSON source et d'un brouillon validé."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from grocery_audit.data import normalize_master


def append_receipt(raw, preview):
    master = deepcopy(raw)
    master.pop("_fetch_log", None)
    if master.get("schema_version") != "4.0_GROCERY_AUDIT":
        raise ValueError("unsupported_schema")
    receipts, products = master["receipts"], master["products"]
    receipt, new_products = deepcopy(preview["receipt"]), preview["new_products"]
    if any(str(item["receipt_id"]) == str(receipt["receipt_id"]) for item in receipts):
        raise ValueError("duplicate_receipt")
    if set(products) & set(new_products):
        raise ValueError("duplicate_product")
    products.update(deepcopy(new_products))
    if any(item.get("canonical_id") not in products for item in receipt["items"]):
        raise ValueError("unknown_product")
    receipt["status"] = "VALIDATED"
    receipts.append(receipt)
    summary = master.setdefault("summary", {})
    summary["receipt_count"] = len(receipts)
    summary["validated_receipt_count"] = sum(item.get("status") == "VALIDATED" for item in receipts)
    for key in ("gross_amount", "discount_amount", "net_amount", "loyalty_amount"):
        total = sum((Decimal(str(item.get(key, 0))) for item in receipts), Decimal(0))
        summary[key] = float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    master["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    normalize_master(master)
    return master
