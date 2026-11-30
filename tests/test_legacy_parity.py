"""Oracle JavaScript historique : seuls les noms sont adaptés, jamais les résultats."""

import json
from dataclasses import asdict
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
    assert not issues
    assert filter_choices(data) == renamed(expected["choices"])
    for scope in expected["scopes"]:
        tickets, items, _ = select_data(data, renamed(scope["filters"]))
        old_tickets, old_items = renamed(scope["tickets"]), renamed(scope["items"])
        actual_tickets = [
            {**asdict(t.receipt), **{f"filtered_{k}": v for k, v in asdict(t.totals).items()}}
            for t in tickets
        ]
        actual_items = [
            {
                **asdict(i.line),
                **{
                    k: getattr(i.receipt, k)
                    for k in ("receipt_id", "purchase_date", "store_brand", "store_city")
                },
            }
            for i in items
        ]
        assert [project(t, RECEIPT_FIELDS) for t in actual_tickets] == [
            project(t, RECEIPT_FIELDS) for t in old_tickets
        ]
        item_fields = (*ITEM_FIELDS, "receipt_id", "purchase_date", "store_brand", "store_city")
        assert [project(i, item_fields) for i in actual_items] == [project(i, item_fields) for i in old_items]
        assert [[project(asdict(i), ITEM_FIELDS) for i in t.items] for t in tickets] == [
            [project(i, ITEM_FIELDS) for i in t["filtered_items"]] for t in old_tickets
        ]
        m = asdict(dashboard(tickets))
        keys = {
            "total_tickets": "totalTickets",
            "total_gross": "totalGross",
            "total_discount": "totalDiscount",
            "total_net": "totalNet",
            "total_cashback": "totalCashback",
            "real_net_cost": "realNetCost",
            "total_saved": "totalSaved",
            "discount_rate": "discountRate",
            "avg_gross": "avgGross",
            "avg_net": "avgNet",
        }
        assert {keys[k]: v for k, v in m.items()} == scope["metrics"]
        assert [asdict(row) for row in summarize_stores(tickets)] == scope["stores"]
    for case in expected["comparisons"]:
        options = {
            "only_multi" if key == "onlyMulti" else key: value for key, value in case["options"].items()
        }
        if options.get("unit") == "u":
            options["unit"] = "unit"
        _, items, _ = select_data(data, renamed(expected["scopes"][0]["filters"]))
        actual = []
        for product in compare_prices(data, items, **options):
            value = asdict(product)
            value.update(
                minPrice=value.pop("min_price"),
                maxPrice=value.pop("max_price"),
                spreadPct=value.pop("spread_pct"),
                distinctStores=value.pop("distinct_stores"),
            )
            value["observations"] = list(value["observations"])
            actual.append(value)
        assert actual == renamed(case["products"])
