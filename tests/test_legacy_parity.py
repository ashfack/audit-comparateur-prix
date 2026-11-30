"""Oracle JavaScript historique : seuls les noms sont adaptés, jamais les résultats."""

import json
from pathlib import Path

from grocery_audit.analysis import compare_prices, dashboard, filter_choices, select_data, summarize_stores
from grocery_audit.data import normalize_master

FIXTURES = Path(__file__).parent / "fixtures"
# Projection explicite des résultats de l’ancien moteur vers les noms v4.
FIELDS = {
    "ticket_id": "receipt_id",
    "date": "purchase_date",
    "tier": "brand_type",
    "line_no": "line_number",
    "qty": "quantity",
    "norm_qty": "total_quantity",
    "normalized_unit_price_ttc": "net_price_per_unit",
    "gross_total": "gross_amount",
    "discount_total": "discount_amount",
    "net_paid": "net_amount",
    "loyalty_cashback": "loyalty_amount",
}
ITEM_FIELDS = (
    "line_number",
    "raw_label",
    "canonical_id",
    "canonical_name",
    "category",
    "brand_type",
    "quantity",
    "total_quantity",
    "unit",
    "is_voided",
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "net_price_per_unit",
)
RECEIPT_FIELDS = (
    "receipt_id",
    "purchase_date",
    "store_brand",
    "store_city",
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "filtered_gross",
    "filtered_discount",
    "filtered_net",
    "filtered_cashback",
)


def renamed(value):
    if isinstance(value, list):
        return [renamed(item) for item in value]
    if isinstance(value, dict):
        return {FIELDS.get(key, key): renamed(item) for key, item in value.items()}
    return value


def project(row, fields):
    # Le prix nul d’une annulation reste désormais nul, sans effet sur les calculs.
    return {
        field: None if field == "net_price_per_unit" and row.get("is_voided") else row[field]
        for field in fields
    }


def test_javascript_parity(raw):
    expected = json.loads((FIXTURES / "legacy-results.json").read_text())
    data, issues = normalize_master(raw)
    assert [{"level": row["level"], "code": row["code"]} for row in issues] == expected["issues"]
    assert filter_choices(data) == renamed(expected["choices"])
    for scope in expected["scopes"]:
        tickets, items, _ = select_data(data, renamed(scope["filters"]))
        old_tickets, old_items = renamed(scope["tickets"]), renamed(scope["items"])
        assert [project(t, RECEIPT_FIELDS) for t in tickets] == [
            project(t, RECEIPT_FIELDS) for t in old_tickets
        ]
        assert [
            project(i, (*ITEM_FIELDS, "receipt_id", "purchase_date", "store_brand", "store_city"))
            for i in items
        ] == [
            project(i, (*ITEM_FIELDS, "receipt_id", "purchase_date", "store_brand", "store_city"))
            for i in old_items
        ]
        assert [[project(i, ITEM_FIELDS) for i in t["filtered_items"]] for t in tickets] == [
            [project(i, ITEM_FIELDS) for i in t["filtered_items"]] for t in old_tickets
        ]
        assert dashboard(tickets) == scope["metrics"]
        assert summarize_stores(tickets) == scope["stores"]
    for case in expected["comparisons"]:
        options = {
            "only_multi" if key == "onlyMulti" else key: value for key, value in case["options"].items()
        }
        if options.get("unit") == "u":
            options["unit"] = "unit"
        _, items, _ = select_data(data, renamed(expected["scopes"][0]["filters"]))
        assert compare_prices(data, items, **options) == renamed(case["products"])
