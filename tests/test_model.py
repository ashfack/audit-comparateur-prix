from copy import deepcopy

import pytest

from grocery_audit.analysis import DEFAULT_FILTERS, cents, compare_prices, dashboard, money_sum, select_data
from grocery_audit.data import DataError, normalize_master
from grocery_audit.source import export_csv


def test_money_rounding():
    assert cents(-1.005) == -101
    assert money_sum([0.1, 0.2]) == 0.3
    assert money_sum([0.01] * 1000) == 10


@pytest.mark.parametrize(
    "field,value",
    [
        ("line_total_ttc_after_discount", "invalide"),
        ("line_total_ttc_after_discount", True),
        ("weight_or_volume", 0),
        ("unit_measure", "g"),
        ("canonical_id", ""),
        ("is_voided", "non"),
    ],
)
def test_bad_line_identifies_source(raw, field, value):
    raw["tickets_history"][0]["items"][0][field] = value
    with pytest.raises(DataError, match="Ticket 1, ligne 1"):
        normalize_master(raw)


@pytest.mark.parametrize(
    "change",
    [
        "schema",
        "date",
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
    elif change == "date":
        raw["tickets_history"][0]["date"] = "2026-02-30"
    elif change == "duplicate_ticket":
        raw["tickets_history"][1]["ticket_id"] = 1
    elif change == "duplicate_line":
        raw["tickets_history"][1]["items"][1]["line_number"] = 1
    elif change == "missing_items":
        del raw["tickets_history"][0]["items"]
    elif change == "null_item":
        raw["tickets_history"][0]["items"] = [None]
    else:
        product = raw["products_catalog"]["MILK"]
        raw["products_catalog"] = [product, product]
    with pytest.raises(DataError):
        normalize_master(raw)


def test_pack_fallback_and_decimal_strings(raw):
    item = raw["tickets_history"][0]["items"][0]
    del item["weight_or_volume"]
    item["line_total_ttc_after_discount"] = "27,45"
    item["is_voided"] = "false"
    before = deepcopy(raw)
    data, _ = normalize_master(raw)
    result = data["tickets_history"][0]["items"][0]
    assert result["norm_qty"] == 32
    assert result["net_amount"] == 27.45
    assert not result["is_voided"]
    assert raw == before


def test_gross_alias_derives_missing_net(raw):
    item = raw["tickets_history"][0]["items"][0]
    del item["line_total_ttc_after_discount"]
    del item["unit_price_ttc_before_discount"]
    item["line_total_ttc_before_discount"] = 36.6
    assert normalize_master(raw)[0]["tickets_history"][0]["items"][0]["net_amount"] == 27.45


def test_reconciliation_is_visible_without_rewriting_amounts(raw):
    raw["tickets_history"][0]["total_ttc_paid"] = 100
    raw["tickets_history"][0]["items"][0]["normalized_unit_price_ttc"] = 3
    raw["summary_stats"] = {"total_tickets": 999, "total_ttc_paid_eur": 999}
    data, issues = normalize_master(raw)
    assert data["tickets_history"][0]["net_paid"] == 100
    assert {row["code"] for row in issues} >= {
        "UNIT_PRICE_MISMATCH",
        "TICKET_AMOUNT_MISMATCH",
        "TICKET_EQUATION_MISMATCH",
        "SUMMARY_COUNT_MISMATCH",
        "SUMMARY_MISMATCH",
    }


def test_missing_catalog_warns_but_keeps_valid_line(raw):
    del raw["products_catalog"]["MILK"]
    data, issues = normalize_master(raw)
    assert data["tickets_history"][0]["items"][0]["canonical_id"] == "MILK"
    assert any(row["code"] == "MISSING_PRODUCT" for row in issues)


def test_active_units_and_incompatible_measurements(raw):
    data, _ = normalize_master(raw)
    _, items, _ = select_data(data, DEFAULT_FILTERS)
    base = dict(items[0], canonical_id="__proto__", norm_qty=1, unit="u")
    for alias in ("unit", "u"):
        assert len(compare_prices(data, [base], unit=alias)) == 1
    assert len(compare_prices(data, [base, dict(base, unit="kg")])) == 2


def test_cancelled_line_is_not_csv_or_comparison_data(raw):
    data, issues = normalize_master(raw)
    tickets, items, _ = select_data(data, dict(DEFAULT_FILTERS, store="Magasin B"))
    assert len(items) == 2
    assert tickets[0]["filtered_gross"] == 6.67
    assert tickets[0]["filtered_discount"] == 4.29
    assert dashboard(tickets)["totalNet"] == 2.38
    assert "FRUIT" not in export_csv(items).decode("utf-8-sig")
    assert {issue["code"] for issue in issues} == {"VOIDED_INCLUDED"}


def test_csv_quotes_and_formula_strings():
    csv = export_csv([dict(raw_label='=HYPERLINK("example")', net_amount=-1.5)]).decode("utf-8-sig")
    assert '"\'=HYPERLINK(""example"")"' in csv
    assert '"-1.5"' in csv


@pytest.mark.parametrize("value,expected", [(4.7375, 4.737), (1.0625, 1.063), (-1.0625, -1.063)])
def test_unit_price_keeps_javascript_binary_rounding(raw, value, expected):
    data, _ = normalize_master(raw)
    _, items, _ = select_data(data, DEFAULT_FILTERS)
    item = dict(items[0], normalized_unit_price_ttc=value)
    assert compare_prices(data, [item])[0]["minPrice"] == expected
