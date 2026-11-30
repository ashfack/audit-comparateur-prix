"""Adaptateur du schéma v4 : normalisation et contrôles, sans interface graphique."""

import math
import re
from datetime import date

from grocery_audit.analysis import AMOUNTS, cents, line_totals, money_sum, unit_name
from grocery_audit.config import SCHEMA_VERSION


class DataError(ValueError):
    """Le message contient le ticket et la ligne lorsque l'erreur leur appartient."""


def first(record, *keys, default=None):
    return next((record[key] for key in keys if record.get(key) is not None), default)


def text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


def number(value, path, default=None):
    if value is None or value == "":
        if default is None:
            raise DataError(f"{path} : nombre requis.")
        return default
    if isinstance(value, str) and re.fullmatch(r"-?\d+(?:[.,]\d+)?", value.strip()):
        value = float(value.strip().replace(",", "."))
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DataError(f"{path} : nombre invalide.")
    return value


def entries(value, path):
    if value is None:
        return []
    if not isinstance(value, dict):
        raise DataError(f"{path} : dictionnaire attendu.")
    return value.items()


def record(value, path):
    if not isinstance(value, dict):
        raise DataError(f"{path} : objet attendu.")
    return value


def flag(value, path):
    if value is None or value is False or value == "false":
        return False
    if value is True or value == "true":
        return True
    raise DataError(f"{path} : booléen attendu (true ou false).")


def add_issue(issues, code, message, level="warning"):
    issues.append(dict(level=level, code=code, message=message))


def normalize_item(raw, index, receipt_id, catalog, issues):
    item = record(raw, f"Ticket {receipt_id}, ligne {index + 1}")
    line_number = text(first(item, "line_number", default=index + 1))
    path = f"Ticket {receipt_id}, ligne {line_number}"
    cid = text(item.get("canonical_id")).strip()
    if not cid:
        raise DataError(f"{path} : canonical_id requis.")
    product = catalog.get(cid, {})
    if cid not in catalog:
        add_issue(issues, "MISSING_PRODUCT", f"{path} : produit {cid} absent du catalogue.")
    voided = flag(item.get("is_voided"), path + ".is_voided")
    quantity = number(item.get("quantity"), path + ".quantity", 1)
    factor = product.get("quantity_per_item")
    fallback = quantity * number(factor, path + ".facteur catalogue") if factor is not None else quantity
    total_quantity = number(item.get("total_quantity"), path + ".quantité totale", fallback)
    unit = unit_name(first(item, "unit", default=product.get("unit")))
    if quantity <= 0 or total_quantity <= 0 or unit not in ("kg", "L", "unit"):
        raise DataError(f"{path} : quantité strictement positive et unité kg, L ou unit requises.")
    discount = number(item.get("discount_amount"), path + ".remise", 0)
    gross_value = item.get("gross_amount")
    if gross_value is None and item.get("gross_price_per_item") is not None:
        gross_value = money_sum([number(item["gross_price_per_item"], path + ".prix brut") * quantity])
    gross = number(gross_value, path + ".brut") if gross_value is not None else None
    net_value = item.get("net_amount")
    if net_value is None and gross is None:
        raise DataError(f"{path} : montant brut ou net requis.")
    net = number(net_value, path + ".net") if net_value is not None else money_sum([gross, -discount])
    gross = money_sum([net, discount]) if gross is None else gross
    loyalty = number(item.get("loyalty_amount"), path + ".fidélité", 0)
    price = number(item.get("net_price_per_unit"), path + ".prix normalisé", net / total_quantity)
    if not voided and abs(price - net / total_quantity) > 0.001:
        add_issue(
            issues, "UNIT_PRICE_MISMATCH", f"{path} : prix normalisé différent du net divisé par la quantité."
        )
    if abs(cents(gross) - cents(discount) - cents(net)) > 1:
        add_issue(issues, "LINE_AMOUNT_MISMATCH", f"{path} : brut − remise différent du net.")
    return {
        **item,
        "line_number": line_number,
        "canonical_id": cid,
        "raw_label": text(item.get("raw_label")),
        "canonical_name": text(
            first(item, "canonical_name", default=first(product, "canonical_name", default=cid))
        ),
        "category": text(
            first(item, "category", default=first(product, "category", default="Non catégorisé"))
        ),
        "brand_type": text(
            first(item, "brand_type", default=first(product, "brand_type", default="UNKNOWN"))
        ),
        "quantity": quantity,
        "total_quantity": total_quantity,
        "unit": unit,
        "is_voided": voided,
        **{
            field: money_sum([value])
            for field, value in zip(AMOUNTS.values(), (gross, discount, net, loyalty))
        },
        "net_price_per_unit": None if voided and item.get("net_price_per_unit") is None else price,
    }


def normalize_master(payload):
    if not isinstance(payload, dict):
        raise DataError("receipts : tableau requis.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise DataError(f"schema_version : version attendue {SCHEMA_VERSION} (v4 uniquement).")
    if not isinstance(payload.get("receipts"), list):
        raise DataError("receipts : tableau requis.")
    catalog, issues, tickets, ids = {}, [], [], set()
    raw_catalog = payload.get("products")
    for key, raw in entries(raw_catalog, "products"):
        product = record(raw, f"products.{key}")
        cid = text(first(product, "canonical_id", default=key))
        if not cid.strip() or cid in catalog:
            raise DataError(f"products.{key} : canonical_id absent ou dupliqué.")
        if key != cid:
            raise DataError(f"products.{key} : clé différente de canonical_id.")
        product = dict(product, canonical_id=cid, unit=unit_name(product.get("unit")))
        if product.get("quantity_per_item") is not None:
            factor = number(product["quantity_per_item"], f"products.{cid}.quantity_per_item")
            if factor <= 0:
                raise DataError(f"products.{cid} : quantité par article strictement positive requise.")
            product["quantity_per_item"] = factor
        catalog[cid] = product
    for index, raw in enumerate(payload["receipts"]):
        ticket = record(raw, f"Ticket {index + 1}")
        tid = text(ticket.get("receipt_id"))
        path = f"Ticket {tid or index + 1}"
        if not tid.strip() or tid in ids:
            raise DataError(f"{path} : receipt_id absent ou dupliqué.")
        ids.add(tid)
        try:
            if date.fromisoformat(ticket["purchase_date"]).isoformat() != ticket["purchase_date"]:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise DataError(f"{path} : date réelle attendue au format AAAA-MM-JJ.") from None
        if not isinstance(ticket.get("items"), list):
            raise DataError(f"{path} : items doit être un tableau.")
        items = [normalize_item(item, i, tid, catalog, issues) for i, item in enumerate(ticket["items"])]
        if len({item["line_number"] for item in items}) != len(items):
            raise DataError(f"{path} : numéro de ligne dupliqué.")
        active_totals = line_totals([item for item in items if not item["is_voided"]])
        declared = {
            key: number(ticket.get(field), f"{path}.{field}", active_totals[key])
            for key, field in AMOUNTS.items()
        }

        def differs(totals):
            return any(abs(cents(declared[key]) - cents(totals[key])) > 1 for key in AMOUNTS)

        if differs(active_totals):
            explained = not differs(line_totals(items))
            delta = ", ".join(
                f"{key} {money_sum([declared[key], -active_totals[key]]):.2f} €" for key in AMOUNTS
            )
            add_issue(
                issues,
                "VOIDED_INCLUDED" if explained else "TICKET_AMOUNT_MISMATCH",
                f"{path} : les totaux déclarés incluent les annulations ; celles-ci ne sont pas des économies commerciales."
                if explained
                else f"{path} : écart entre totaux déclarés et lignes actives ({delta}).",
                "info" if explained else "warning",
            )
        if abs(cents(declared["gross"]) - cents(declared["discount"]) - cents(declared["net"])) > 1:
            add_issue(
                issues, "TICKET_EQUATION_MISMATCH", f"{path} : brut déclaré − remises différent du net."
            )
        if ticket.get("status") != "VALIDATED":
            add_issue(
                issues,
                "TICKET_STATUS",
                f"{path} : statut {ticket.get('status', 'absent')} ; ticket conservé.",
            )
        tickets.append(
            {
                **ticket,
                "receipt_id": tid,
                "items": items,
                "store_brand": text(first(ticket, "store_brand", default="Enseigne inconnue")),
                "store_city": text(ticket.get("store_city")),
                **{field: money_sum([declared[key]]) for key, field in AMOUNTS.items()},
            }
        )
    aliases = {}
    for key, raw in entries(payload.get("product_aliases"), "product_aliases"):
        alias = record(raw, f"product_aliases.{key}")
        cid = text(first(alias, "canonical_id", default=key)).strip()
        if not cid or cid in aliases:
            raise DataError(f"product_aliases.{key} : canonical_id absent ou dupliqué.")
        if key != cid:
            raise DataError(f"product_aliases.{key} : clé différente de canonical_id.")
        if cid not in catalog:
            add_issue(issues, "MISSING_PRODUCT", f"Alias {cid} : produit absent du catalogue.")
        aliases[cid] = dict(alias, canonical_id=cid)
    summary = payload.get("summary", {})
    if isinstance(summary, dict):
        for field in AMOUNTS.values():
            if (
                summary.get(field) is not None
                and abs(
                    cents(number(summary[field], f"summary.{field}"))
                    - cents(money_sum(t[field] for t in tickets))
                )
                > 1
            ):
                add_issue(issues, "SUMMARY_MISMATCH", f"summary.{field} : différent de la somme des tickets.")
        counts = {
            "receipt_count": len(tickets),
            "validated_receipt_count": sum(t.get("status") == "VALIDATED" for t in tickets),
        }
        for field, expected in counts.items():
            if summary.get(field) is not None and number(summary[field], f"summary.{field}") != expected:
                add_issue(
                    issues, "SUMMARY_COUNT_MISMATCH", f"summary.{field} : nombre différent des tickets."
                )
    return {
        **payload,
        "schema_version": SCHEMA_VERSION,
        "receipts": tickets,
        "product_aliases": aliases,
        "products": catalog,
    }, issues
