"""Adaptateur du schéma v3 : normalisation et contrôles, sans interface graphique."""

import math
import re
from datetime import date

from grocery_audit.analysis import AMOUNTS, TICKET_AMOUNTS, cents, line_totals, money_sum, unit_name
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
    if not isinstance(value, (dict, list)):
        raise DataError(f"{path} : objet ou tableau attendu.")
    return list(value.items()) if isinstance(value, dict) else [(str(i), v) for i, v in enumerate(value)]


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


def normalize_item(raw, index, ticket_id, catalog, issues):
    item = record(raw, f"Ticket {ticket_id}, ligne {index + 1}")
    line_no = text(first(item, "line_no", "line_number", default=index + 1))
    path = f"Ticket {ticket_id}, ligne {line_no}"
    cid = text(item.get("canonical_id")).strip()
    if not cid:
        raise DataError(f"{path} : canonical_id requis.")
    product = catalog.get(cid, {})
    if cid not in catalog:
        add_issue(issues, "MISSING_PRODUCT", f"{path} : produit {cid} absent du catalogue.")
    voided = flag(item.get("is_voided"), path + ".is_voided")
    qty = number(item.get("qty"), path + ".qty", 1)
    factor = first(product, "unit_volume_or_weight", "unit_factor")
    fallback = qty * number(factor, path + ".facteur catalogue") if factor is not None else qty
    quantity = number(first(item, "norm_qty", "weight_or_volume"), path + ".quantité totale", fallback)
    unit = unit_name(
        first(
            item,
            "unit",
            "unit_measure",
            default=first(product, "default_unit", "standard_unit", "standard_measure"),
        )
    )
    if quantity <= 0 or unit not in ("kg", "L", "unit"):
        raise DataError(f"{path} : quantité strictement positive et unité kg, L ou u requises.")
    discount = number(first(item, "discount_amount", "discount_amount_ttc"), path + ".remise", 0)
    gross_value = first(item, "gross_amount", "line_total_ttc_before_discount")
    if gross_value is None and item.get("unit_price_ttc_before_discount") is not None:
        gross_value = money_sum([number(item["unit_price_ttc_before_discount"], path + ".prix brut") * qty])
    gross = number(gross_value, path + ".brut") if gross_value is not None else None
    net_value = first(item, "net_amount", "line_total_ttc_after_discount")
    if net_value is None and gross is None:
        raise DataError(f"{path} : montant brut ou net requis.")
    net = number(net_value, path + ".net") if net_value is not None else money_sum([gross, -discount])
    gross = money_sum([net, discount]) if gross is None else gross
    loyalty = number(first(item, "loyalty_amount", "loyalty_cashback_amount_ttc"), path + ".fidélité", 0)
    price = number(item.get("normalized_unit_price_ttc"), path + ".prix normalisé", net / quantity)
    if not voided and abs(price - net / quantity) > 0.001:
        add_issue(
            issues, "UNIT_PRICE_MISMATCH", f"{path} : prix normalisé différent du net divisé par la quantité."
        )
    if abs(cents(gross) - cents(discount) - cents(net)) > 1:
        add_issue(issues, "LINE_AMOUNT_MISMATCH", f"{path} : brut − remise différent du net.")
    return {
        **item,
        "line_no": line_no,
        "canonical_id": cid,
        "raw_label": text(item.get("raw_label")),
        "canonical_name": text(
            first(item, "canonical_name", default=first(product, "canonical_name", default=cid))
        ),
        "category": text(
            first(item, "category", default=first(product, "category", default="Non catégorisé"))
        ),
        "tier": text(first(item, "tier", default=first(product, "tier", default="UNKNOWN"))),
        "qty": qty,
        "norm_qty": quantity,
        "unit": unit,
        "is_voided": voided,
        **{
            field: money_sum([value])
            for field, value in zip(AMOUNTS.values(), (gross, discount, net, loyalty))
        },
        "normalized_unit_price_ttc": price,
    }


def normalize_master(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("tickets_history"), list):
        raise DataError("tickets_history : tableau requis.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise DataError(f"schema_version : version attendue {SCHEMA_VERSION}.")
    catalog, issues, tickets, ids = {}, [], [], set()
    raw_catalog = payload.get("products_catalog")
    for key, raw in entries(raw_catalog, "products_catalog"):
        product = record(raw, f"products_catalog.{key}")
        cid = text(first(product, "canonical_id", default="" if isinstance(raw_catalog, list) else key))
        if not cid.strip() or cid in catalog:
            raise DataError(f"products_catalog.{key} : canonical_id absent ou dupliqué.")
        catalog[cid] = product
    for index, raw in enumerate(payload["tickets_history"]):
        ticket = record(raw, f"Ticket {index + 1}")
        tid = text(ticket.get("ticket_id"))
        path = f"Ticket {tid or index + 1}"
        if not tid.strip() or tid in ids:
            raise DataError(f"{path} : ticket_id absent ou dupliqué.")
        ids.add(tid)
        try:
            if date.fromisoformat(ticket["date"]).isoformat() != ticket["date"]:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise DataError(f"{path} : date réelle attendue au format AAAA-MM-JJ.") from None
        if not isinstance(ticket.get("items"), list):
            raise DataError(f"{path} : items doit être un tableau.")
        items = [normalize_item(item, i, tid, catalog, issues) for i, item in enumerate(ticket["items"])]
        if len({item["line_no"] for item in items}) != len(items):
            raise DataError(f"{path} : numéro de ligne dupliqué.")
        active_totals = line_totals([item for item in items if not item["is_voided"]])
        source_fields = (
            "total_ttc_before_discounts",
            "total_discounts_ttc",
            "total_ttc_paid",
            "total_loyalty_cashback_ttc",
        )
        declared = {
            key: number(first(ticket, field, source), f"{path}.{key}", active_totals[key])
            for (key, field), source in zip(TICKET_AMOUNTS.items(), source_fields)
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
                "ticket_id": tid,
                "items": items,
                "store_brand": text(first(ticket, "store_brand", "enseigne", default="Enseigne inconnue")),
                "store_city": text(first(ticket, "store_city", "ville", default="")),
                **{field: money_sum([declared[key]]) for key, field in TICKET_AMOUNTS.items()},
            }
        )
    aliases = [
        {"mapping_id": key, **record(value, f"alias_mappings.{key}")}
        for key, value in entries(payload.get("alias_mappings"), "alias_mappings")
    ]
    summary = payload.get("summary_stats", {})
    if isinstance(summary, dict):
        summary_keys = (
            "total_ttc_before_discounts_eur",
            "total_discounts_ttc_eur",
            "total_ttc_paid_eur",
            "total_loyalty_cashback_ttc_eur",
        )
        for key, field in zip(summary_keys, TICKET_AMOUNTS.values()):
            if (
                summary.get(key) is not None
                and abs(
                    cents(number(summary[key], f"summary_stats.{key}"))
                    - cents(money_sum(t[field] for t in tickets))
                )
                > 1
            ):
                add_issue(
                    issues, "SUMMARY_MISMATCH", f"summary_stats.{key} : différent de la somme des tickets."
                )
        if summary.get("total_tickets") is not None and summary["total_tickets"] != len(tickets):
            add_issue(
                issues,
                "SUMMARY_COUNT_MISMATCH",
                "summary_stats.total_tickets : nombre différent des tickets présents.",
            )
    data = {
        **payload,
        "tickets_history": tickets,
        "alias_mappings": aliases,
        "products_catalog": [{**product, "canonical_id": cid} for cid, product in catalog.items()],
    }
    return data, issues
