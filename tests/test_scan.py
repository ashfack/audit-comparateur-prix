"""Prototype OCR : les données proviennent toujours d’exemples fictifs."""

import io
import json
from unittest.mock import patch

from PIL import Image

from grocery_audit.data import normalize_master
from grocery_audit.scan import TextLine, parse_ocr, product_candidates, read_document, recognize
from grocery_audit.scan_preview import make_preview


def test_spatial_blocks_are_grouped_without_silent_product_assignment(raw):
    data, _ = normalize_master(raw)
    lines = [
        TextLine("MILK", 0.9, 10, 5, 10),
        TextLine("2,50€", 0.9, 12, 100, 10),
        TextLine("TOTAL A PAYER", 0.9, 30, 5, 10),
        TextLine("2,50€", 0.9, 31, 100, 10),
    ]
    draft = parse_ocr(lines, data.products, data.product_aliases)
    assert draft.total == 2.5 and draft.lines[0].raw_label == "MILK"
    assert "MILK" in product_candidates("LAIT PACK", data.products, data.product_aliases)
    assert draft.lines[0].candidates == product_candidates("MILK", data.products, data.product_aliases)


def test_image_decoding_and_fake_engine():
    buffer = io.BytesIO()
    Image.new("RGB", (40, 20), "white").save(buffer, format="PNG")
    assert read_document(buffer.getvalue())[0].shape == (20, 40, 3)

    class Result:
        json = {"res": {"rec_texts": ["LAIT"], "rec_scores": [0.9], "rec_boxes": [[1, 2, 20, 12]]}}

    class Engine:
        def predict(self, image):
            return [Result()]

    with patch("grocery_audit.scan.ocr_engine", return_value=Engine()):
        lines = recognize(buffer.getvalue())
    assert lines == [TextLine("LAIT", 0.9, 2, 1, 10)]


def test_preview_is_v4_receipt_and_does_not_modify_master(raw):
    data, _ = normalize_master(raw)
    totals = dict(
        receipt_id="3", gross_amount="2.50", discount_amount="0", net_amount="2,50", loyalty_amount="0"
    )
    rows = [
        dict(
            include=True,
            raw_label="LAIT",
            quantity=1,
            total_quantity=8,
            unit="L",
            gross_amount=2.5,
            discount_amount=0,
            net_amount=2.5,
            loyalty_amount=0,
            is_voided=False,
        )
    ]
    output, problems = make_preview("Boutique", "Ville", "2026-11-30", totals, rows, ["MILK"], {}, data)
    assert not problems
    assert output["receipt"]["receipt_id"] == 3 and output["receipt"]["items"][0]["canonical_id"] == "MILK"
    payload = dict(raw, receipts=[*raw["receipts"], output["receipt"]], summary={})
    loaded, _ = normalize_master(payload)
    assert len(loaded.receipts) == 3 and len(data.receipts) == 2
    json.dumps(output, allow_nan=False)


def test_missing_fields_and_unknown_product_do_not_create_values(raw):
    data, _ = normalize_master(raw)
    rows = [
        dict(
            include=True,
            raw_label="",
            quantity=None,
            total_quantity=None,
            unit="",
            gross_amount=None,
            discount_amount=None,
            net_amount=None,
            loyalty_amount=None,
        )
    ]
    output, issues = make_preview("", "", "bad", {}, rows, [""], {}, data)
    assert {
        "scan.missing_store",
        "scan.invalid_date",
        "scan.choose_product",
        "scan.missing_line_fields",
        "scan.missing_label",
        "scan.missing_receipt_id",
    } <= set(issues)
    assert output["receipt"]["items"][0]["canonical_id"] is None
    assert output["receipt"]["items"][0]["gross_amount"] is None
    json.dumps(output, allow_nan=False)


def test_total_priority_and_multiline_product(raw):
    data, _ = normalize_master(raw)
    text = [
        "POIRE 1,20",
        "CHOCOLAT 150G",
        "2 X 2,50€ 5,00",
        "Total 3 articles 6,20",
        "Reste à payer 5,20",
        "Total Bon immediat 1,00",
        "BONUS 2,00",
    ]
    draft = parse_ocr(
        [TextLine(line, 1, index * 20, 0) for index, line in enumerate(text)],
        data.products,
        data.product_aliases,
    )
    assert draft.total == 5.2
    assert len(draft.lines) == 2
    assert draft.lines[1].raw_label.startswith("CHOCOLAT 150G")
    assert draft.lines[1].net_amount == 5.0


def make_text_pdf():
    # Le montant est volontairement déclaré avant son libellé dans le flux du PDF.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    content = b"BT /F1 12 Tf 200 200 Td (5.20) Tj ET BT /F1 12 Tf 20 200 Td (Total a payer) Tj ET BT /F1 12 Tf 20 250 Td (POIRE 1.20) Tj ET"
    objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    data = b"%PDF-1.4\n"
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % number + obj + b"\nendobj\n"
    start = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    data += b"".join(b"%010d 00000 n \n" % offset for offset in offsets[1:])
    data += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % start
    return data


def test_pdf_text_uses_visual_positions_without_ocr(raw):
    import pytest

    pytest.importorskip("pypdfium2")
    data, _ = normalize_master(raw)
    with patch("grocery_audit.scan.ocr_engine", side_effect=AssertionError("OCR should not run")):
        lines = recognize(make_text_pdf())
    draft = parse_ocr(lines, data.products, data.product_aliases)
    assert draft.total == 5.2
    assert len(draft.lines) == 1 and "POIRE" in draft.lines[0].raw_label


def test_image_only_pdf_falls_back_to_ocr():
    import pytest

    pytest.importorskip("pypdfium2")
    buffer = io.BytesIO()
    Image.new("RGB", (40, 20), "white").save(buffer, format="PDF")
    expected = [TextLine("IMAGE", 0.9, 0, 0)]
    with patch("grocery_audit.scan.ocr_images", return_value=expected) as ocr:
        assert recognize(buffer.getvalue()) == expected
    assert ocr.call_count == 1


def test_exact_alias_and_quantities_are_suggested_without_guessing_discount(raw):
    from grocery_audit.scan import receipt_aliases

    data, _ = normalize_master(raw)
    lines = [
        TextLine("LAIT PACK 2 x 2,00 4,00", 1, 0, 0),
        TextLine("TOTAL AVANT REMISES 4,00", 1, 20, 0),
        TextLine("TOTAL A PAYER 3,00", 1, 40, 0),
    ]
    draft = parse_ocr(lines, data.products, data.product_aliases, receipt_aliases(data.receipts))
    line = draft.lines[0]
    assert (line.raw_label, line.selected, line.quantity, line.total_quantity, line.unit) == (
        "LAIT PACK",
        "MILK",
        2,
        16,
        "L",
    )
    assert line.net_amount == 4 and draft.gross == 4 and draft.discount == 1 and draft.total == 3


def test_ambiguous_alias_is_never_preselected(raw):
    from dataclasses import replace

    from grocery_audit.scan import match_product

    data, _ = normalize_master(raw)
    products = dict(data.products)
    products["ANOTHER"] = replace(products["MILK"], canonical_id="ANOTHER", raw_aliases=("LAIT PACK",))
    assert match_product("LAIT PACK", products, data.product_aliases) == ""


def test_unmatched_suggestion_does_not_invent_brand_or_group():
    from grocery_audit.scan import suggested_product

    assert suggested_product("POMMES 2KG") == ("Pommes 2Kg", "POMMES_2KG")


def test_discount_only_assigned_to_an_unambiguous_single_line(raw):
    data, _ = normalize_master(raw)

    def draft(values):
        return parse_ocr(
            [TextLine(text, 1, index * 20, 0) for index, text in enumerate(values)],
            data.products,
            data.product_aliases,
        )

    single = draft(["LAIT PACK 1 x 4,00 4,00", "Remise immédiate 1,00-"])
    assert single.lines[0].discount_amount == 1
    repeated = draft(["LAIT PACK 1 x 4,00 4,00", "Remise immédiate -1,00", "LAIT PACK 1 x 4,00 4,00"])
    assert len(repeated.lines) == 1
    assert repeated.lines[0].discount_amount == 1
    assert repeated.lines[0].net_amount == 8


def test_discount_details_reconcile_and_fidelity_total_is_not_allocated(raw):
    data, _ = normalize_master(raw)
    values = [
        "LAIT PACK 2 x 2,00 4,00",
        "POIRE 1,00",
        "Total 3 articles 5,00",
        "Bon immediat 1,00",
        "Reste à payer 4,00",
        "BONS DE REDUCTION",
        "LAIT PACK (Lot de 2) 1,00",
        "Total Bon immediat 1,00",
        "Vous venez d'obtenir : 3,00 €",
    ]
    draft = parse_ocr(
        [TextLine(value, 1, i * 20, 0) for i, value in enumerate(values)], data.products, data.product_aliases
    )
    assert (draft.gross, draft.discount, draft.total, draft.loyalty) == (5, 1, 4, 3)
    assert [line.discount_amount for line in draft.lines] == [1, 0]
    assert all(line.loyalty_amount == 0 for line in draft.lines)


def test_unreconciled_receipt_does_not_assign_unexplained_discount_or_zero(raw):
    data, _ = normalize_master(raw)
    values = ["LAIT PACK 4,00", "Total avant remises 5,00", "Total a payer 4,00"]
    draft = parse_ocr(
        [TextLine(value, 1, i * 20, 0) for i, value in enumerate(values)], data.products, data.product_aliases
    )
    assert draft.discount == 1
    assert draft.lines[0].discount_amount is None


def test_repeated_items_are_grouped_without_losing_discount(raw):
    data, _ = normalize_master(raw)
    values = [
        "LAIT PACK 1 x 2,00 2,00",
        "Remise immédiate -1,00",
        "LAIT PACK 1 x 2,00 2,00",
        "Total avant remises 4,00",
        "Total a payer 3,00",
    ]
    draft = parse_ocr(
        [TextLine(value, 1, i * 20, 0) for i, value in enumerate(values)], data.products, data.product_aliases
    )
    (line,) = draft.lines
    assert (line.quantity, line.total_quantity, line.net_amount, line.discount_amount) == (2, 16, 4, 1)


def test_store_wide_discount_is_not_assigned_to_the_last_unknown_line(raw):
    from grocery_audit.scan import SuggestedLine, reconcile_financials

    lines = [SuggestedLine("POMME", 2, (), discount_amount=1), SuggestedLine("POIRE", 3, ())]
    result, _, _, _ = reconcile_financials(lines, [], [], 5, 3, 2, None)
    assert result[1].discount_amount is None


def test_store_and_city_matching_handles_long_names_and_accents():
    from grocery_audit.models import Receipt
    from grocery_audit.scan import suggest_store

    def receipt(brand, city):
        return Receipt("1", "", brand, city, 0, 0, 0, 0, ())

    records = [
        receipt("Carrefour", "SAINT-BRICE-SOUS-FORET"),
        receipt("Carrefour Market", "LUZARCHES"),
        receipt("E.Leclerc", "MOISSELLES DOMONT"),
    ]
    assert suggest_store("Carrefour Market\nLuzarches", records) == ("Carrefour Market", "LUZARCHES")
    assert suggest_store("CARREFOUR\nST BRICE BIENVENUE", records) == ("Carrefour", "SAINT-BRICE-SOUS-FORET")
    assert suggest_store("C E N T RE E . L E C L E RC\nMO I S S E L L E S D OMO N T", records) == (
        "E.Leclerc",
        "MOISSELLES DOMONT",
    )
    assert suggest_store("ST BRICE", records) == ("", "SAINT-BRICE-SOUS-FORET")
    assert suggest_store("ENSEIGNE INCONNUE\nAUTREVILLE", records) == ("", "")


def test_store_and_city_ambiguities_are_not_silently_chosen():
    from grocery_audit.models import Receipt
    from grocery_audit.scan import suggest_store

    records = [
        Receipt("1", "", "Shop One", "SAINT-MARTIN-DU-NORD", 0, 0, 0, 0, ()),
        Receipt("2", "", "Shop One", "SAINT-MARTIN-DU-SUD", 0, 0, 0, 0, ()),
    ]
    assert suggest_store("SHOP ONE\nST MARTIN", records) == ("Shop One", "")
    assert suggest_store("SHOP ONE\nST MARTIN DU NORD", records) == ("Shop One", "SAINT-MARTIN-DU-NORD")


def test_scale_strategy_interprets_two_line_articles(raw):
    from grocery_audit.receipt_strategies import select_strategy

    data, _ = normalize_master(raw)
    values = ["Article kg €/kg", "FRUIT", "12345 2,500 2,00 5,00", "Total: 1 5,00"]
    assert select_strategy(values).name == "scale"
    draft = parse_ocr(
        [TextLine(value, 1, i * 20, 0) for i, value in enumerate(values)], data.products, data.product_aliases
    )
    assert len(draft.lines) == 1
    line = draft.lines[0]
    assert (line.raw_label, line.quantity, line.total_quantity, line.unit, line.net_amount) == (
        "FRUIT",
        2.5,
        2.5,
        "kg",
        5,
    )
    assert draft.total == 5
    assert "12345 2,500 2,00 5,00" in draft.text


def test_scale_strategy_rejects_mismatched_amount_and_other_formats():
    from grocery_audit.receipt_strategies import select_strategy

    assert select_strategy(["Article kg €/kg", "FRUIT", "12345 2,500 2,00 50,00"]).name == "standard"
    assert select_strategy(["FRUIT 2,500kg 2,00€/kg 5,00"]).name == "standard"
    assert select_strategy(["NUMERO 12345", "2,500 2,00 5,00"]).name == "standard"


def test_scale_strategy_handles_skewed_ocr_blocks_and_digits_in_product(raw):
    from grocery_audit.receipt_strategies import select_strategy

    data, _ = normalize_master(raw)
    values = [
        "Article kg €/kg",
        "CUISSE DE POULET HALAL 400+ 2,50 10,10",
        "60017 4,040",
        "MERGUEZ 0,700 9,99 6,99",
        "30019",
        "Total: 2 17,09",
    ]
    assert select_strategy(values).name == "scale"
    draft = parse_ocr(
        [TextLine(value, 1, i * 20, 0) for i, value in enumerate(values)], data.products, data.product_aliases
    )
    assert [(line.raw_label, line.quantity, line.unit, line.net_amount) for line in draft.lines] == [
        ("CUISSE DE POULET HALAL 400+", 4.04, "kg", 10.1),
        ("MERGUEZ", 0.7, "kg", 6.99),
    ]
    assert draft.total == 17.09


def test_scale_strategy_rejects_ambiguous_or_inconsistent_skewed_weights():
    from grocery_audit.receipt_strategies import select_strategy

    assert select_strategy(["Article kg €/kg", "POULET 4,040 2,50 10,10", "60017 4,040"]).name == "standard"
    assert select_strategy(["Article kg €/kg", "POULET 2,50 100,10", "60017 4,040"]).name == "standard"
