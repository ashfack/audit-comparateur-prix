from copy import deepcopy
from dataclasses import replace

import pytest

from grocery_audit.analysis import DEFAULT_FILTERS, cents, compare_prices, dashboard, money_sum, select_data
from grocery_audit.data import DataError, normalize_master


def test_money_rounding():
    assert cents(-1.005) == -101
    assert money_sum([0.1, 0.2]) == 0.3
    assert money_sum([0.01] * 1000) == 10


@pytest.mark.parametrize(
    "field,value",
    [
        ("net_amount", "invalide"),
        ("net_amount", True),
        ("total_quantity", 0),
        ("unit", "g"),
        ("unit", "u"),
        ("canonical_id", ""),
        ("is_voided", "non"),
    ],
)
def test_bad_line_identifies_source(raw, field, value):
    raw["receipts"][0]["items"][0][field] = value
    with pytest.raises(DataError, match="Ticket 1, ligne 1"):
        normalize_master(raw)


@pytest.mark.parametrize(
    "change",
    [
        "schema",
        "purchase_date",
        "duplicate_ticket",
        "duplicate_line",
        "missing_items",
        "null_item",
        "duplicate_product",
    ],
)
def test_invalid_structure(raw, change):
    if change == "schema":
        raw["schema_version"] = "other"
    elif change == "purchase_date":
        raw["receipts"][0]["purchase_date"] = "2026-02-30"
    elif change == "duplicate_ticket":
        raw["receipts"][1]["receipt_id"] = 1
    elif change == "duplicate_line":
        raw["receipts"][1]["items"][1]["line_number"] = 1
    elif change == "missing_items":
        del raw["receipts"][0]["items"]
    elif change == "null_item":
        raw["receipts"][0]["items"] = [None]
    else:
        product = raw["products"]["MILK"]
        raw["products"] = [product, product]
    with pytest.raises(DataError):
        normalize_master(raw)


def test_pack_fallback_and_decimal_strings(raw):
    item = raw["receipts"][0]["items"][0]
    del item["total_quantity"]
    item["net_amount"] = "27,45"
    item["is_voided"] = "false"
    before = deepcopy(raw)
    data, _ = normalize_master(raw)
    result = data.receipts[0].items[0]
    assert result.total_quantity == 32
    assert result.net_amount == 27.45
    assert not result.is_voided
    assert raw == before


def test_gross_alias_derives_missing_net(raw):
    item = raw["receipts"][0]["items"][0]
    del item["net_amount"]
    del item["gross_price_per_item"]
    item["gross_amount"] = 36.6
    assert normalize_master(raw)[0].receipts[0].items[0].net_amount == 27.45


def test_reconciliation_is_visible_without_rewriting_amounts(raw):
    raw["receipts"][0]["net_amount"] = 100
    raw["receipts"][0]["items"][0]["net_price_per_unit"] = 3
    raw["summary"] = {"receipt_count": 999, "net_amount": 999}
    data, issues = normalize_master(raw)
    assert data.receipts[0].net_amount == 100
    assert {row["code"] for row in issues} >= {
        "UNIT_PRICE_MISMATCH",
        "TICKET_AMOUNT_MISMATCH",
    }


def test_missing_catalog_warns_but_keeps_valid_line(raw):
    del raw["products"]["MILK"]
    data, issues = normalize_master(raw)
    assert data.receipts[0].items[0].canonical_id == "MILK"
    assert any(row["code"] == "MISSING_PRODUCT" for row in issues)


def test_active_units_and_incompatible_measurements(raw):
    data, _ = normalize_master(raw)
    _, items, _ = select_data(data, DEFAULT_FILTERS)
    base = replace(
        items[0], line=replace(items[0].line, canonical_id="__proto__", total_quantity=1, unit="unit")
    )
    assert len(compare_prices(data, [base], unit="unit")) == 1
    assert len(compare_prices(data, [base, replace(base, line=replace(base.line, unit="kg"))])) == 2


def test_cancelled_line_is_not_comparison_data(raw):
    data, issues = normalize_master(raw)
    tickets, items, _ = select_data(data, dict(DEFAULT_FILTERS, store="Magasin B"))
    assert len(items) == 2
    assert tickets[0].totals.gross == 6.67
    assert tickets[0].totals.discount == 4.29
    assert dashboard(tickets).total_net == 2.38
    assert all(item.line.canonical_id != "FRUIT" for item in items)
    assert not issues


@pytest.mark.parametrize("value,expected", [(4.7375, 4.737), (1.0625, 1.063), (-1.0625, -1.063)])
def test_unit_price_keeps_javascript_binary_rounding(raw, value, expected):
    data, _ = normalize_master(raw)
    _, items, _ = select_data(data, DEFAULT_FILTERS)
    item = replace(items[0], line=replace(items[0].line, net_price_per_unit=value))
    assert compare_prices(data, [item])[0].min_price == expected


def test_receipt_loyalty_can_include_global_reward(raw):
    receipt = raw["receipts"][0]
    receipt["loyalty_amount"] = 4
    data, issues = normalize_master(raw)
    assert data.receipts[0].loyalty_amount == 4
    assert data.receipts[0].items[0].loyalty_amount == 1
    assert not any(issue["code"] == "TICKET_AMOUNT_MISMATCH" for issue in issues)


def test_receipt_loyalty_cannot_be_less_than_attributed_line_reward(raw):
    raw["receipts"][0]["loyalty_amount"] = 0
    _, issues = normalize_master(raw)
    assert any(issue["code"] == "TICKET_AMOUNT_MISMATCH" for issue in issues)
