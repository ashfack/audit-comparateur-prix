"""Résultats capturés avant migration sur des données fictives, sans Node en CI."""

import json
from pathlib import Path

from grocery_audit.analysis import compare_prices, dashboard, filter_choices, select_data, summarize_stores
from grocery_audit.data import normalize_master


def test_javascript_parity(raw):
    expected = json.loads((Path(__file__).parent / "fixtures/legacy-results.json").read_text())
    data, issues = normalize_master(raw)
    assert data == expected["data"]
    assert [{"level": row["level"], "code": row["code"]} for row in issues] == expected["issues"]
    assert filter_choices(data) == expected["choices"]
    for scope in expected["scopes"]:
        tickets, items, _ = select_data(data, scope["filters"])
        assert tickets == scope["tickets"]
        assert items == scope["items"]
        assert dashboard(tickets) == scope["metrics"]
        assert summarize_stores(tickets) == scope["stores"]
    for case in expected["comparisons"]:
        options = {
            "only_multi" if key == "onlyMulti" else key: value for key, value in case["options"].items()
        }
        _, items, _ = select_data(data, expected["scopes"][0]["filters"])
        assert compare_prices(data, items, **options) == case["products"]
