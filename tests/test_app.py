from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from grocery_audit import source
from grocery_audit.data import DataError, normalize_master

APP = Path(__file__).parents[1] / "app.py"


def snapshot(raw):
    data, issues = normalize_master(raw)
    return dict(data=data, issues=issues)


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
        "Scanner un ticket",
    ]
    assert at.metric[3].value == "29,83 €"
    assert not at.get("file_uploader")
    assert len(frame(at, "minPrice")) == 2
    at.selectbox(key="filter_store").select("Magasin B").run()
    assert not at.exception
    assert at.metric[3].value == "2,38 €"
    at.radio(key="price_mode").set_value("gross").run()
    at.text_input(key="catalog_search").set_value("lait").run()
    assert not at.exception
    assert len(frame(at, "quantity_per_item")) == 1
    assert loader.call_count == 1


def test_active_unit_filter_accepts_unit(raw, monkeypatch):
    raw["receipts"][0]["items"].append(
        dict(
            line_number=2,
            canonical_id="FRUIT",
            raw_label="FRUIT",
            quantity=1,
            total_quantity=1,
            unit="unit",
            net_amount=2,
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
    assert "snapshot" not in at.session_state
    next(button for button in at.button if button.label == "Réessayer").click().run()
    assert not at.exception
    assert not at.error
    assert at.metric[3].value == "29,83 €"
    assert loader.call_count == 3


def test_new_snapshot_resets_filters_removed_from_options(raw, monkeypatch):
    smaller = dict(raw, receipts=raw["receipts"][:1])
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
    assert any("ANNULÉ" in element.value for element in at.get("html"))
    empty = dict(raw, receipts=[])
    at = app(monkeypatch, Mock(return_value=snapshot(empty)))
    assert not at.exception
    assert at.metric[0].value == "0"


def test_optional_metadata_and_malformed_alias_lists_do_not_break_views(raw, monkeypatch):
    raw["_fetch_log"] = "non communiqué"
    raw["products"]["MILK"]["raw_aliases"] = "pas une liste"
    raw["products"]["CHIPS"]["raw_aliases"] = ["CHIPS"]
    raw["product_aliases"]["MILK"]["raw_aliases"] = None
    at = app(monkeypatch, Mock(return_value=snapshot(raw)))
    assert not at.exception
    aliases = frame(at, "quantity_per_item")["raw_aliases"].tolist()
    assert len(aliases[0]) == 0
    assert list(aliases[1]) == ["CHIPS"]


def test_scanner_password_gate_and_language_change_do_not_reload_master(raw, monkeypatch):
    loader = Mock(return_value=snapshot(raw))
    monkeypatch.setattr(source, "fetch_master", loader)
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.run()
    assert at.text_input(key="scan_password")
    assert not at.get("file_uploader")
    at.text_input(key="scan_password").set_value("incorrect")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    assert at.error and not at.get("file_uploader")
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    assert not at.exception
    assert at.radio(key="scan_source").value == "camera"
    at.radio(key="scan_source").set_value("file").run()
    assert at.get("file_uploader")
    at.selectbox(key="language").select("en").run()
    assert not at.exception and at.radio(key="scan_source").value == "file"
    assert loader.call_count == 1


def test_scanner_displays_each_page_of_uploaded_pdf(raw, monkeypatch):
    import io

    from PIL import Image

    from grocery_audit.views import scanner

    image = Image.new("RGB", (40, 40), "white")
    upload = io.BytesIO()
    image.save(upload, format="PDF", save_all=True, append_images=[image])
    monkeypatch.setattr(source, "fetch_master", Mock(return_value=snapshot(raw)))
    monkeypatch.setattr(scanner.st, "file_uploader", lambda *args, **kwargs: upload)
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.run()
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    at.radio(key="scan_source").set_value("file").run()
    assert not at.exception
    assert len(at.session_state["scan_pdf_pages"]) == 2
    assert at.button(key="scan_analyze")


def test_scanner_preselects_alias_and_prefills_quantities(raw, monkeypatch):
    import io

    from PIL import Image

    from grocery_audit.scan import TextLine
    from grocery_audit.views import scanner

    upload = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(upload, format="PNG")
    monkeypatch.setattr(source, "fetch_master", Mock(return_value=snapshot(raw)))
    monkeypatch.setattr(scanner.st, "file_uploader", lambda *args, **kwargs: upload)
    monkeypatch.setattr(
        scanner,
        "recognize",
        lambda _: [
            TextLine("Magasin A", 1, 0, 0),
            TextLine("Ville A", 1, 20, 0),
            TextLine("LAIT PACK 2 x 2,00 4,00", 1, 40, 0),
        ],
    )
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.run()
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    at.radio(key="scan_source").set_value("file").run()
    at.button(key="scan_analyze").click().run()
    assert not at.exception
    assert at.text_input(key="scan_receipt_id").value == "3"
    at.text_input(key="scan_receipt_id").set_value("42").run()
    assert at.text_input(key="scan_store").value == "Magasin A"
    assert at.text_input(key="scan_city").value == "Ville A"
    at.text_input(key="scan_city").set_value("Ville corrigée").run()
    at.selectbox(key="language").select("en").run()
    assert at.text_input(key="scan_city").value == "Ville corrigée"
    assert at.text_input(key="scan_receipt_id").value == "42"
    assert at.selectbox(key="scan_product_0").value == "MILK"
    row = at.session_state["scan_last_rows"][0]
    assert (row["quantity"], row["total_quantity"], row["unit"], row["gross_amount"]) == (2, 16, "L", 4)
    assert row["discount_amount"] is None or row["discount_amount"] != row["discount_amount"]


def test_next_receipt_id_handles_empty_and_gaps(raw):
    from grocery_audit.views.scanner import next_receipt_id

    data, _ = normalize_master(raw)
    assert next_receipt_id(()) == 1
    assert next_receipt_id(data.receipts) == 3
    assert next_receipt_id(data.receipts[1:]) == 1


def test_scanner_new_product_suggests_catalog_values_and_accepts_new_ones(raw, monkeypatch):
    import io

    from PIL import Image

    from grocery_audit.scan import TextLine
    from grocery_audit.views import scanner

    upload = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(upload, format="PNG")
    loader = Mock(return_value=snapshot(raw))
    monkeypatch.setattr(source, "fetch_master", loader)
    monkeypatch.setattr(scanner.st, "file_uploader", lambda *args, **kwargs: upload)
    monkeypatch.setattr(scanner, "recognize", lambda _: [TextLine("PRODUIT INEDIT 4,00", 1, 0, 0)])
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.run()
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    at.radio(key="scan_source").set_value("file").run()
    at.button(key="scan_analyze").click().run()
    at.selectbox(key="scan_product_0").select("__new__").run()
    assert not at.exception
    assert "LAIT" in at.selectbox(key="scan_new_group_0").options
    assert "Crémerie" in at.selectbox(key="scan_new_category_0").options
    at.selectbox(key="scan_new_group_0").select("LAIT").run()
    at.selectbox(key="scan_new_category_0").select("Crémerie").run()
    assert not at.exception
    assert at.selectbox(key="scan_new_group_0").value == "LAIT"
    assert at.selectbox(key="scan_new_category_0").value == "Crémerie"
    at.selectbox(key="language").select("en").run()
    assert not at.exception
    assert at.selectbox(key="scan_new_group_0").value == "LAIT"
    assert at.selectbox(key="scan_new_category_0").value == "Crémerie"
    assert loader.call_count == 1


def test_scanner_new_group_and_category_reach_preview(raw, monkeypatch):
    import io
    import json

    from PIL import Image

    from grocery_audit.scan import TextLine
    from grocery_audit.views import scanner

    upload = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(upload, format="PNG")
    monkeypatch.setattr(source, "fetch_master", Mock(return_value=snapshot(raw)))
    monkeypatch.setattr(scanner.st, "file_uploader", lambda *args, **kwargs: upload)
    monkeypatch.setattr(scanner, "recognize", lambda _: [TextLine("PRODUIT INEDIT 4,00", 1, 0, 0)])
    selectbox = scanner.st.selectbox
    captured = {}

    def select_with_custom_values(*args, **kwargs):
        key = kwargs.get("key")
        if key in ("scan_new_group_0", "scan_new_category_0"):
            captured[key] = kwargs
            return "NOUVEAU_GROUPE" if "group" in key else "Nouvelle catégorie"
        return selectbox(*args, **kwargs)

    monkeypatch.setattr(scanner.st, "selectbox", select_with_custom_values)
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.run()
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    at.radio(key="scan_source").set_value("file").run()
    at.button(key="scan_analyze").click().run()
    at.selectbox(key="scan_product_0").select("__new__").run()
    at.selectbox(key="scan_new_tier_0").select("MDD").run()
    at.selectbox(key="scan_new_unit_0").select("unit").run()
    at.number_input(key="scan_new_factor_0").set_value(1.0).run()
    at.button(key="scan_preview").click().run()
    assert not at.exception
    assert all(value["accept_new_options"] for value in captured.values())
    output = json.loads(at.get("json")[0].value)
    product = next(iter(output["new_products"].values()))
    assert product["group_id"] == "NOUVEAU_GROUPE"
    assert product["category"] == "Nouvelle catégorie"


def test_scanner_saves_master_and_refreshes_after_confirmation(raw, monkeypatch):
    import io

    from PIL import Image

    from grocery_audit import scan_preview
    from grocery_audit.scan import TextLine
    from grocery_audit.views import scanner

    initial = snapshot(raw)
    initial["raw"] = raw
    loader = Mock(return_value=initial)
    monkeypatch.setattr(source, "fetch_master", loader)
    upload = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(upload, format="PNG")
    monkeypatch.setattr(scanner.st, "file_uploader", lambda *args, **kwargs: upload)
    monkeypatch.setattr(scanner, "recognize", lambda _: [TextLine("LAIT PACK 1,00", 1, 0, 0)])
    new_receipt = dict(raw["receipts"][0], receipt_id=3, status="DRAFT")
    monkeypatch.setattr(
        scan_preview, "make_preview", lambda *args: ({"receipt": new_receipt, "new_products": {}}, [])
    )
    save = Mock()
    monkeypatch.setattr(source, "save_master", save)
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.secrets["SCAN_PASSWORD"] = "secret-test"
    at.secrets["APPS_SCRIPT_WRITE_TOKEN"] = "write-secret-test"
    at.run()
    at.text_input(key="scan_password").set_value("secret-test")
    next(button for button in at.button if button.label == "Déverrouiller").click().run()
    at.radio(key="scan_source").set_value("file").run()
    at.button(key="scan_analyze").click().run()
    assert save.call_count == 0
    at.button(key="scan_save").click().run()
    assert not at.exception
    assert save.call_count == 1 and loader.call_count == 2
    sent = save.call_args.args[0]
    assert sent["receipts"][-1]["receipt_id"] == 3
    assert sent["receipts"][-1]["status"] == "VALIDATED"
    assert len(raw["receipts"]) == 2
