"""Langue de l’interface et absence de relecture lors du changement."""

from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from grocery_audit import source
from grocery_audit.data import DataError, normalize_master
from grocery_audit.i18n import catalog, render_message

APP = Path(__file__).parents[1] / "app.py"


def test_catalogs_match():
    import string

    fr, en = catalog("fr"), catalog("en")
    assert fr.keys() == en.keys()
    formatter = string.Formatter()

    def fields(value):
        return {field for _, field, _, _ in formatter.parse(value) if field}

    for key in fr:
        assert fields(fr[key]) == fields(en[key]), key


def test_language_switch_retains_filters_and_snapshot(raw, monkeypatch):
    raw["receipts"][0]["items"][0]["net_price_per_unit"] = 2
    data, issues = normalize_master(raw)
    loader = Mock(return_value={"data": data, "issues": issues})
    monkeypatch.setattr(source, "fetch_master", loader)
    at = AppTest.from_file(str(APP), default_timeout=15).run()
    at.selectbox(key="filter_store").select("Magasin B").run()
    at.selectbox(key="language").select("en").run()
    assert not at.exception
    assert [tab.label for tab in at.tabs] == [
        "Dashboard",
        "Price comparison",
        "Receipts",
        "Catalogue and aliases",
        "Scan receipt",
    ]
    assert at.selectbox(key="filter_store").value == "Magasin B"
    assert at.metric[3].value == "2,38 €"
    assert loader.call_count == 1
    assert any("unit price differs" in warning.value for warning in at.warning)
    at.selectbox(key="language").select("fr").run()
    assert not at.exception and loader.call_count == 1
    assert any("prix normalisé différent" in warning.value for warning in at.warning)


def test_error_changes_language_without_retry(monkeypatch):
    loader = Mock(side_effect=DataError.from_template("errors.invalid_number", path="Ticket 1, ligne 2"))
    monkeypatch.setattr(source, "fetch_master", loader)
    at = AppTest.from_file(str(APP), default_timeout=15).run()
    assert "nombre invalide" in at.error[0].value
    at.selectbox(key="language").select("en").run()
    assert "Receipt 1, line 2: invalid number" in at.error[0].value
    assert loader.call_count == 1


def test_diagnostic_templates(monkeypatch):
    monkeypatch.setattr("grocery_audit.i18n.st.session_state", {"language": "en"})
    assert (
        render_message("warnings.receipt_total_mismatch", {"path": "Ticket 7"})
        == "Receipt 7: totals differ from the lines."
    )
    assert render_message("errors.drive_timeout", {"timeout": 20}) == "Drive loading timed out (20 s). Retry."


def test_structured_error_from_loader_switches_without_fetch(raw, monkeypatch):
    raw["schema_version"] = "incorrect"
    loader = Mock(side_effect=lambda: normalize_master(raw))
    monkeypatch.setattr(source, "fetch_master", loader)
    at = AppTest.from_file(str(APP), default_timeout=15).run()
    assert "version attendue" in at.error[0].value
    at.selectbox(key="language").select("en").run()
    assert "expected version 4.0_GROCERY_AUDIT" in at.error[0].value
    assert loader.call_count == 1
    at.selectbox(key="language").select("fr").run()
    assert "version attendue" in at.error[0].value
    assert loader.call_count == 1


def test_translation_keys_follow_convention_and_code_references_exist():
    import ast
    import re

    from grocery_audit.views.common import LABELS
    from grocery_audit.views.filters import FILTERS

    messages = catalog("fr")
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+", key) for key in messages)
    assert all(key in messages for key in LABELS.values() if key != "#")
    assert all(key in messages for key in FILTERS.values())
    package = Path(__file__).parents[1] / "src" / "grocery_audit"
    for path in package.rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = ast.unparse(node.func)
            if name in ("t", "translate", "render_message", "DataError.from_template"):
                index = 0
            elif name == "add_issue":
                index = 2
            else:
                continue
            if len(node.args) <= index:
                continue
            arg = node.args[index]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                assert arg.value in messages, f"{path.name}:{node.lineno}: {arg.value}"


def test_language_translates_ticket_table_and_modes(raw, monkeypatch):
    data, issues = normalize_master(raw)
    loader = Mock(return_value={"data": data, "issues": issues})
    monkeypatch.setattr(source, "fetch_master", loader)
    at = AppTest.from_file(str(APP), default_timeout=15).run()
    at.selectbox(key="language").select("en").run()
    assert not at.exception
    assert at.text_input(key="ticket_search").label == "Search receipts or items"
    assert at.radio(key="price_mode").label == "Price mode"
    assert any("Receipt label" in e.value and "VOIDED" in e.value for e in at.get("html"))
    assert loader.call_count == 1
