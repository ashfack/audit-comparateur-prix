from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from grocery_audit import source
from grocery_audit.data import DataError, normalize_master

APP = Path(__file__).parents[1] / "app.py"


def snapshot(raw):
    data, issues = normalize_master(raw)
    return dict(raw=deepcopy(raw), data=data, issues=issues)


def app(monkeypatch, loader):
    monkeypatch.setattr(source, "fetch_master", loader)
    return AppTest.from_file(str(APP), default_timeout=15).run()


def frame(at, field):
    return next(element.value for element in at.dataframe if field in element.value.columns)


def test_native_views_and_filter_reruns_do_not_refetch(raw, monkeypatch):
    loader = Mock(return_value=snapshot(raw))
    at = app(monkeypatch, loader)
    assert not at.exception
    assert [tab.label for tab in at.tabs] == [
        "Tableau de bord",
        "Comparateur",
        "Tickets",
        "Catalogue et alias",
    ]
    assert at.metric[3].value == "29,83 €"
    assert not at.get("file_uploader")
    assert len(at.get("download_button")) == 2
    assert len(frame(at, "minPrice")) == 2
    at.selectbox(key="filter_store").select("Magasin B").run()
    assert not at.exception
    assert at.metric[3].value == "2,38 €"
    at.radio(key="price_mode").set_value("gross").run()
    at.text_input(key="catalog_search").set_value("lait").run()
    assert not at.exception
    assert len(frame(at, "default_unit")) == 1
    assert loader.call_count == 1


def test_active_unit_filter_accepts_u(raw, monkeypatch):
    raw["tickets_history"][0]["items"].append(
        dict(
            line_number=2,
            canonical_id="FRUIT",
            raw_label="FRUIT",
            qty=1,
            weight_or_volume=1,
            unit_measure="u",
            line_total_ttc_after_discount=2,
            is_voided=False,
        )
    )
    at = app(monkeypatch, Mock(return_value=snapshot(raw)))
    at.selectbox(key="comparison_unit").select("unit").run()
    assert not at.exception
    compared = frame(at, "minPrice")
    assert compared["canonical_id"].tolist() == ["FRUIT"]
    assert compared["unit"].tolist() == ["u"]


def test_failed_refresh_clears_views_and_retry_recovers(raw, monkeypatch):
    loader = Mock(side_effect=[snapshot(raw), DataError("Panne simulée"), snapshot(raw)])
    at = app(monkeypatch, loader)
    at.button(key="refresh").click().run()
    assert not at.exception
    assert at.error[0].value == "Panne simulée"
    assert len(at.metric) == 0
    assert not at.get("download_button")
    assert "snapshot" not in at.session_state
    next(button for button in at.button if button.label == "Réessayer").click().run()
    assert not at.exception
    assert not at.error
    assert at.metric[3].value == "29,83 €"
    assert loader.call_count == 3


def test_new_snapshot_resets_filters_removed_from_options(raw, monkeypatch):
    smaller = dict(raw, tickets_history=raw["tickets_history"][:1])
    at = app(monkeypatch, Mock(side_effect=[snapshot(raw), snapshot(smaller)]))
    at.selectbox(key="filter_store").select("Magasin B").run()
    at.button(key="refresh").click().run()
    assert not at.exception
    assert at.selectbox(key="filter_store").value == "ALL"
    assert at.metric[3].value == "27,45 €"


def test_empty_dataset_and_no_matching_lines(raw, monkeypatch):
    at = app(monkeypatch, Mock(return_value=snapshot(raw)))
    at.selectbox(key="filter_category").select("Fruits").run()
    assert not at.exception
    assert at.metric[3].value == "0,00 €"
    assert frame(at, "line_status")["line_status"].tolist() == ["ANNULÉ"]
    empty = dict(raw, tickets_history=[])
    at = app(monkeypatch, Mock(return_value=snapshot(empty)))
    assert not at.exception
    assert at.metric[0].value == "0"


def test_optional_metadata_and_malformed_alias_lists_do_not_break_views(raw, monkeypatch):
    raw["_fetch_log"] = "non communiqué"
    raw["products_catalog"]["MILK"]["raw_aliases"] = "pas une liste"
    raw["products_catalog"]["CHIPS"]["raw_aliases"] = ["CHIPS"]
    raw["alias_mappings"]["MILK"]["raw_aliases"] = None
    at = app(monkeypatch, Mock(return_value=snapshot(raw)))
    assert not at.exception
    aliases = frame(at, "default_unit")["raw_aliases"].tolist()
    assert len(aliases[0]) == 0
    assert list(aliases[1]) == ["CHIPS"]
