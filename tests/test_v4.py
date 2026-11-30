"""Contrat v4, démonstration publique et comportements observables de migration."""

import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest

from grocery_audit.analysis import DEFAULT_FILTERS, compare_prices, dashboard, select_data
from grocery_audit.data import DataError, normalize_master
from test_app import app, frame, snapshot

ROOT = Path(__file__).parents[1]


def test_v3_is_rejected(raw):
    raw["schema_version"] = "3.3_STRICT_AUDIT_MASTER"
    with pytest.raises(DataError, match="v4 uniquement"):
        normalize_master(raw)


def test_demo_is_complete_and_usable():
    raw = json.loads((ROOT / "docs/demo.json").read_text())
    original = deepcopy(raw)
    data, issues = normalize_master(raw)
    tickets, items, _ = select_data(data, DEFAULT_FILTERS)
    assert raw == original
    assert len(tickets) == 3
    assert all(len(t.items) == 3 for t in tickets)
    assert len(items) == 8
    assert {i.line.unit for i in items} == {"L", "kg", "unit"}
    assert dashboard(tickets).total_net == 39.1
    assert not issues
    voided = next(i for t in data.receipts for i in t.items if i.is_voided)
    assert voided.net_price_per_unit is None
    assert all(set(a) == {"canonical_id", "reason", "raw_aliases"} for a in raw["product_aliases"].values())
    for t in raw["receipts"]:
        for i in t["items"]:
            assert i["canonical_id"] in raw["products"]


def test_explicit_gross_and_net_unit_price_are_preserved(raw):
    item = raw["receipts"][0]["items"][0]
    item.update(gross_price_per_item=100, net_price_per_unit=0.857812345)
    data, _ = normalize_master(raw)
    result = data.receipts[0].items[0]
    assert result.gross_amount == 36.6
    assert result.net_price_per_unit == 0.857812345


def test_line_gross_is_derived_if_not_provided(raw):
    del raw["receipts"][0]["items"][0]["gross_amount"]
    data, _ = normalize_master(raw)
    assert data.receipts[0].items[0].gross_amount == 36.6


def test_negative_net_and_unit_price_remain_comparable(raw):
    raw["receipts"][0]["items"][0].update(net_amount=-1.6, net_price_per_unit=-0.05)
    data, _ = normalize_master(raw)
    _, items, _ = select_data(data, DEFAULT_FILTERS)
    product = next(p for p in compare_prices(data, items) if p.canonical_id == "MILK")
    assert product.min_price == -0.05


@pytest.mark.parametrize("collection", ["products", "product_aliases"])
def test_dictionary_key_must_match_canonical_id(raw, collection):
    raw[collection]["WRONG"] = raw[collection].pop("MILK")
    with pytest.raises(DataError, match="clé différente"):
        normalize_master(raw)


def test_summary_does_not_affect_browsing(raw):
    raw["summary"] = {"validated_receipt_count": 999, "net_amount": "invalide"}
    data, issues = normalize_master(raw)
    tickets, _, _ = select_data(data, DEFAULT_FILTERS)
    assert dashboard(tickets).total_net == 29.83
    assert not issues


def test_product_alias_labels_are_searchable_without_metadata_duplication(raw, monkeypatch):
    raw["product_aliases"]["MILK"]["raw_aliases"] = ["REFERENCE CAISSE UNIQUE"]
    at = app(monkeypatch, Mock(return_value=snapshot(raw)))
    at.text_input(key="catalog_search").set_value("reference caisse unique").run()
    assert not at.exception
    assert frame(at, "quantity_per_item")["canonical_id"].tolist() == ["MILK"]


def test_old_session_snapshot_is_discarded_on_upgrade(raw, monkeypatch):
    loader = Mock(return_value=snapshot(raw))
    at = app(monkeypatch, loader)
    at.session_state["snapshot"] = {"data": {"schema_version": "3.3_STRICT_AUDIT_MASTER"}, "issues": []}
    at.run()
    assert not at.exception
    assert at.metric[3].value == "29,83 €"
    assert loader.call_count == 2


def test_domain_and_results_are_typed_objects(raw):
    from collections.abc import Mapping
    from grocery_audit.models import (
        Master,
        Receipt,
        TicketLine,
        Product,
        ProductAlias,
        SelectedReceipt,
        SelectedLine,
        ComparedProduct,
    )

    data, _ = normalize_master(raw)
    assert isinstance(data, Master) and not isinstance(data, Mapping)
    assert isinstance(data.receipts[0], Receipt)
    assert isinstance(data.receipts[0].items[0], TicketLine)
    assert isinstance(data.products["MILK"], Product)
    assert isinstance(data.product_aliases["MILK"], ProductAlias)
    tickets, items, _ = select_data(data, DEFAULT_FILTERS)
    assert isinstance(tickets[0], SelectedReceipt) and not isinstance(tickets[0], Mapping)
    assert isinstance(items[0], SelectedLine)
    assert isinstance(compare_prices(data, items)[0], ComparedProduct)
