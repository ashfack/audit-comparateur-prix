"""Adaptateur du schéma v4 : normalisation et contrôles, sans interface graphique."""

import math
import re
from datetime import date

from grocery_audit.analysis import AMOUNTS, cents, line_totals, money_sum, unit_name
from grocery_audit.models import Master, Product, ProductAlias, Receipt, TicketLine
from grocery_audit.config import SCHEMA_VERSION
from grocery_audit.i18n import translate


class DataError(ValueError):
    """Erreur lisible en français et traduisible sans relancer le chargement."""

    @classmethod
    def from_template(cls, template, **params):
        error = cls(translate(template, "fr", **params))
        error.template, error.params = template, params
        return error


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
            raise DataError.from_template("errors.number_required", path=path)
        return default
    if isinstance(value, str) and re.fullmatch(r"-?\d+(?:[.,]\d+)?", value.strip()):
        value = float(value.strip().replace(",", "."))
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DataError.from_template("errors.invalid_number", path=path)
    return value


def entries(value, path):
    if value is None:
        return []
    if not isinstance(value, dict):
        raise DataError.from_template("errors.expected_an_object_keyed_by_id", path=path)
    return value.items()


def record(value, path):
    if not isinstance(value, dict):
        raise DataError.from_template("errors.expected_an_object", path=path)
    return value


def flag(value, path):
    if value is None or value is False or value == "false":
        return False
    if value is True or value == "true":
        return True
    raise DataError.from_template("errors.expected_a_boolean_true_or_false", path=path)


def add_issue(issues, code, template, level="warning", **params):
    issues.append(
        dict(
            level=level,
            code=code,
            message=translate(template, "fr", **params),
            template=template,
            params=params,
        )
    )


def normalize_item(raw, index, receipt_id, catalog, issues):
    item = record(raw, f"Ticket {receipt_id}, ligne {index + 1}")
    line_number = text(first(item, "line_number", default=index + 1))
    path = f"Ticket {receipt_id}, ligne {line_number}"
    cid = text(item.get("canonical_id")).strip()
    if not cid:
        raise DataError.from_template("errors.canonical_id_required", path=path)
    product = catalog.get(cid, {})
    if cid not in catalog:
        add_issue(issues, "MISSING_PRODUCT", "warnings.missing_product", path=path, cid=cid)
    voided = flag(item.get("is_voided"), path + ".is_voided")
    quantity = number(item.get("quantity"), path + ".quantity", 1)
    factor = product.get("quantity_per_item")
    fallback = quantity * number(factor, path + ".facteur catalogue") if factor is not None else quantity
    total_quantity = number(item.get("total_quantity"), path + ".quantité totale", fallback)
    unit = unit_name(first(item, "unit", default=product.get("unit")))
    if quantity <= 0 or total_quantity <= 0 or unit not in ("kg", "L", "unit"):
        raise DataError.from_template("errors.positive_quantities_and_kg_l_or_unit_required", path=path)
    discount = number(item.get("discount_amount"), path + ".remise", 0)
    gross_value = item.get("gross_amount")
    if gross_value is None and item.get("gross_price_per_item") is not None:
        gross_value = money_sum([number(item["gross_price_per_item"], path + ".prix brut") * quantity])
    gross = number(gross_value, path + ".brut") if gross_value is not None else None
    net_value = item.get("net_amount")
    if net_value is None and gross is None:
        raise DataError.from_template("errors.gross_or_net_amount_required", path=path)
    net = number(net_value, path + ".net") if net_value is not None else money_sum([gross, -discount])
    gross = money_sum([net, discount]) if gross is None else gross
    loyalty = number(item.get("loyalty_amount"), path + ".fidélité", 0)
    price = number(item.get("net_price_per_unit"), path + ".prix normalisé", net / total_quantity)
    if not voided and abs(price - net / total_quantity) > 0.001:
        add_issue(
            issues,
            "UNIT_PRICE_MISMATCH",
            "warnings.unit_price_mismatch",
            path=path,
        )
    normalized = {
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
    return TicketLine(
        *(
            normalized[field]
            for field in (
                "line_number",
                "canonical_id",
                "raw_label",
                "canonical_name",
                "category",
                "brand_type",
                "quantity",
                "total_quantity",
                "unit",
                "gross_amount",
                "discount_amount",
                "net_amount",
                "loyalty_amount",
                "net_price_per_unit",
                "is_voided",
            )
        )
    )


def normalize_master(payload):
    if not isinstance(payload, dict):
        raise DataError.from_template("errors.receipts_array_required")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise DataError.from_template(
            "errors.schema_version_expected_version_v4_only",
            SCHEMA_VERSION=SCHEMA_VERSION,
        )
    if not isinstance(payload.get("receipts"), list):
        raise DataError.from_template("errors.receipts_array_required")
    catalog, issues, tickets, ids = {}, [], [], set()
    raw_catalog = payload.get("products")
    for key, raw in entries(raw_catalog, "products"):
        product = record(raw, f"products.{key}")
        cid = text(first(product, "canonical_id", default=key))
        if not cid.strip() or cid in catalog:
            raise DataError.from_template("errors.products_canonical_id_missing_or_duplicated", key=key)
        if key != cid:
            raise DataError.from_template("errors.products_key_differs_from_canonical_id", key=key)
        product = dict(product, canonical_id=cid, unit=unit_name(product.get("unit")))
        if product.get("quantity_per_item") is not None:
            factor = number(product["quantity_per_item"], f"products.{cid}.quantity_per_item")
            if factor <= 0:
                raise DataError.from_template("errors.products_quantity_per_item_must_be_positive", cid=cid)
            product["quantity_per_item"] = factor
        catalog[cid] = product
    for index, raw in enumerate(payload["receipts"]):
        ticket = record(raw, f"Ticket {index + 1}")
        tid = text(ticket.get("receipt_id"))
        path = f"Ticket {tid or index + 1}"
        if not tid.strip() or tid in ids:
            raise DataError.from_template("errors.receipt_id_missing_or_duplicated", path=path)
        ids.add(tid)
        try:
            if date.fromisoformat(ticket["purchase_date"]).isoformat() != ticket["purchase_date"]:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise DataError.from_template(
                "errors.valid_date_required_in_yyyy_mm_dd_format", path=path
            ) from None
        if not isinstance(ticket.get("items"), list):
            raise DataError.from_template("errors.items_must_be_an_array", path=path)
        items = [normalize_item(item, i, tid, catalog, issues) for i, item in enumerate(ticket["items"])]
        if len({item.line_number for item in items}) != len(items):
            raise DataError.from_template("errors.duplicate_line_number", path=path)
        active_totals = line_totals([item for item in items if not item.is_voided])
        declared = {
            key: number(ticket.get(field), f"{path}.{field}", getattr(active_totals, key))
            for key, field in AMOUNTS.items()
        }

        def reconciles(totals):
            for key in AMOUNTS:
                difference = cents(declared[key]) - cents(getattr(totals, key))
                # Une fidélité non attribuée aux articles peut être accordée sur le ticket entier.
                if (key == "cashback" and difference < -1) or (key != "cashback" and abs(difference) > 1):
                    return False
            return True

        if not reconciles(active_totals) and not reconciles(line_totals(items)):
            add_issue(issues, "TICKET_AMOUNT_MISMATCH", "warnings.receipt_total_mismatch", path=path)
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
            raise DataError.from_template(
                "errors.product_aliases_canonical_id_missing_or_duplicated", key=key
            )
        if key != cid:
            raise DataError.from_template("errors.product_aliases_key_differs_from_canonical_id", key=key)
        if cid not in catalog:
            add_issue(issues, "MISSING_PRODUCT", "warnings.alias_missing_product", cid=cid)
        aliases[cid] = dict(alias, canonical_id=cid)
    products = {
        cid: Product(
            cid,
            text(p.get("group_id")),
            text(p.get("canonical_name", cid)),
            text(p.get("category", "Non catégorisé")),
            text(p.get("brand_type", "UNKNOWN")),
            p.get("unit", ""),
            p.get("quantity_per_item"),
            text(p.get("brand")),
            tuple(p["raw_aliases"]) if isinstance(p.get("raw_aliases"), list) else (),
        )
        for cid, p in catalog.items()
    }
    product_aliases = {
        cid: ProductAlias(
            cid,
            text(a.get("reason")),
            tuple(a.get("raw_aliases")) if isinstance(a.get("raw_aliases"), list) else (),
            text(a.get("description")),
        )
        for cid, a in aliases.items()
    }
    receipts = tuple(
        Receipt(
            t["receipt_id"],
            t["purchase_date"],
            t["store_brand"],
            t["store_city"],
            t["gross_amount"],
            t["discount_amount"],
            t["net_amount"],
            t["loyalty_amount"],
            tuple(t["items"]),
            text(t.get("notes")),
        )
        for t in tickets
    )
    log = payload.get("_fetch_log")
    filename = text(log.get("matched_file_name")) if isinstance(log, dict) else ""
    return Master(SCHEMA_VERSION, receipts, products, product_aliases, filename), issues
