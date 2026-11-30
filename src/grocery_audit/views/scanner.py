"""Prototype de lecture et correction ; aucune écriture du master."""

import hashlib
import hmac
import logging
from dataclasses import replace

import pandas as pd
import streamlit as st

from grocery_audit.i18n import t
from grocery_audit.scan import (
    SuggestedLine,
    parse_ocr,
    read_document,
    receipt_aliases,
    recognize,
    suggested_product,
    suggest_store,
)

logger = logging.getLogger(__name__)


def next_receipt_id(receipts):
    """Premier identifiant entier positif non utilisé dans le master chargé."""
    used = {int(receipt.receipt_id) for receipt in receipts if receipt.receipt_id.isdecimal()}
    candidate = 1
    while candidate in used:
        candidate += 1
    return candidate


def scanner_view(data):
    st.caption(t("scan.prototype_note"))
    try:
        password = st.secrets.get("SCAN_PASSWORD", "")
    except (FileNotFoundError, OSError):
        password = ""
    if not isinstance(password, str) or not password:
        st.info(t("scan.password_not_configured"))
        return
    if not st.session_state.get("scan_unlocked"):
        entered = st.text_input(t("scan.password"), type="password", key="scan_password")
        if st.button(t("scan.unlock")):
            if hmac.compare_digest(entered.encode(), password.encode()):
                st.session_state["scan_unlocked"] = True
                st.rerun()
            st.error(t("scan.wrong_password"))
        return
    if "scan_password" in st.session_state:
        del st.session_state["scan_password"]
    mode = st.radio(
        t("scan.image_source"),
        ["camera", "file"],
        format_func={"camera": t("scan.camera"), "file": t("scan.file")}.get,
        horizontal=True,
        key="scan_source",
    )
    image = (
        st.camera_input(t("scan.camera"), key="scan_camera")
        if mode == "camera"
        else st.file_uploader(
            t("scan.file"), type=["jpg", "jpeg", "png", "pdf"], key="scan_file", max_upload_size=10
        )
    )
    if image is None:
        return
    content = image.getvalue()
    fingerprint = hashlib.sha256(content).hexdigest()
    if st.session_state.get("scan_fingerprint") != fingerprint:
        for key in list(st.session_state):
            if key.startswith("scan_") and key not in (
                "scan_unlocked",
                "scan_source",
                "scan_file",
                "scan_camera",
            ):
                del st.session_state[key]
        st.session_state["scan_fingerprint"] = fingerprint
    try:
        if content.startswith(b"%PDF-"):
            if "scan_pdf_pages" not in st.session_state:
                st.session_state["scan_pdf_pages"] = read_document(content)
            pages = st.session_state["scan_pdf_pages"]
            st.image(pages, caption=[t("scan.image_caption")] * len(pages), width=350)
        else:
            st.image(content, caption=t("scan.image_caption"), width="content")
    except (ValueError, ImportError, OSError):
        st.error(t("scan.invalid_document"))
        return
    if st.button(t("scan.analyze"), key="scan_analyze"):
        try:
            with st.spinner(t("scan.analyzing")):
                lines = recognize(content)
                if not lines:
                    st.warning(t("scan.no_text"))
                    st.session_state.pop("scan_draft", None)
                else:
                    for key in list(st.session_state):
                        if key.startswith("scan_") and key not in (
                            "scan_unlocked",
                            "scan_source",
                            "scan_file",
                            "scan_camera",
                            "scan_fingerprint",
                            "scan_pdf_pages",
                            "scan_analyze",
                        ):
                            del st.session_state[key]
                    st.session_state["scan_draft"] = parse_ocr(
                        lines, data.products, data.product_aliases, receipt_aliases(data.receipts)
                    )
        except ValueError:
            st.session_state.pop("scan_draft", None)
            st.error(t("scan.invalid_document"))
        except (ImportError, ModuleNotFoundError):
            st.session_state.pop("scan_draft", None)
            st.error(t("scan.ocr_missing"))
        except MemoryError:
            st.session_state.pop("scan_draft", None)
            st.error(t("scan.ocr_memory"))
        except Exception as error:
            st.session_state.pop("scan_draft", None)
            logger.warning("OCR failed: %s", type(error).__name__)
            st.error(t("scan.ocr_error"))
    draft = st.session_state.get("scan_draft")
    if not draft:
        return
    with st.expander(t("scan.detected_text")):
        st.text(draft.text)
    st.warning(t("scan.check_note"))
    st.caption(t("scan.prefill_note"))
    st.caption(t("scan.financial_prefill_note"))
    suggested_store, suggested_city = suggest_store(draft.text, data.receipts)
    store = st.text_input(t("scan.store"), value=suggested_store, key="scan_store")
    city = st.text_input(t("scan.city"), value=suggested_city, key="scan_city")
    date_text = st.text_input(
        t("scan.date"), value=draft.date or "", key="scan_date", placeholder="AAAA-MM-JJ"
    )
    receipt_id = st.text_input(
        t("scan.receipt_id"), value=str(next_receipt_id(data.receipts)), key="scan_receipt_id"
    )
    gross = st.text_input(
        t("scan.gross"), value=str(draft.gross) if draft.gross is not None else "", key="scan_gross"
    )
    discount = st.text_input(
        t("scan.discount"),
        value=str(draft.discount) if draft.discount is not None else "",
        key="scan_discount",
    )
    total_text = st.text_input(
        t("scan.total"), value=str(draft.total) if draft.total is not None else "", key="scan_total"
    )
    loyalty = st.text_input(
        t("scan.loyalty"), value=str(draft.loyalty) if draft.loyalty is not None else "", key="scan_loyalty"
    )
    if st.button(t("scan.add_line"), key="scan_add_line"):
        previous = st.session_state.get("scan_last_rows", [])
        st.session_state["scan_row_seed"] = previous + [
            {
                "include": True,
                "raw_label": "",
                "detected_amount": None,
                "quantity": None,
                "total_quantity": None,
                "unit": "",
                "gross_amount": None,
                "discount_amount": None,
                "net_amount": None,
                "loyalty_amount": None,
                "is_voided": False,
            }
        ]
        st.session_state["scan_draft"] = replace(draft, lines=draft.lines + (SuggestedLine("", None, ()),))
        st.session_state.pop("scan_rows", None)
        st.rerun()
    existing = {cid: f"{product.canonical_name} · {cid}" for cid, product in data.products.items()}
    choose_label, new_label = t("scan.choose"), t("scan.new_product")
    for index, line in enumerate(draft.lines):
        st.text(f"{index + 1}. {line.raw_label}")
        options = ["", "__new__", *line.candidates, *(cid for cid in existing if cid not in line.candidates)]
        default = line.selected or ("__new__" if line.raw_label and not line.candidates else "")
        st.selectbox(
            t("scan.product"),
            options,
            index=options.index(default),
            format_func=lambda value: (
                choose_label if not value else new_label if value == "__new__" else existing[value]
            ),
            key=f"scan_product_{index}",
        )
    rows = pd.DataFrame(
        [
            {
                "include": True,
                "raw_label": line.raw_label,
                "detected_amount": line.net_amount,
                "quantity": line.quantity,
                "total_quantity": line.total_quantity,
                "unit": line.unit,
                "gross_amount": line.net_amount,
                "discount_amount": line.discount_amount,
                "net_amount": (
                    round(line.net_amount - line.discount_amount, 2)
                    if line.net_amount is not None and line.discount_amount is not None
                    else None
                ),
                "loyalty_amount": line.loyalty_amount,
                "is_voided": False,
            }
            for line in draft.lines
        ],
        columns=[
            "include",
            "raw_label",
            "detected_amount",
            "quantity",
            "total_quantity",
            "unit",
            "gross_amount",
            "discount_amount",
            "net_amount",
            "loyalty_amount",
            "is_voided",
        ],
    )
    if "scan_row_seed" not in st.session_state:
        st.session_state["scan_row_seed"] = rows.to_dict("records")
    rows = pd.DataFrame(st.session_state["scan_row_seed"], columns=rows.columns)
    for field in (
        "detected_amount",
        "quantity",
        "total_quantity",
        "gross_amount",
        "discount_amount",
        "net_amount",
        "loyalty_amount",
    ):
        rows[field] = pd.to_numeric(rows[field], errors="coerce")
    edited = st.data_editor(
        rows,
        num_rows="fixed",
        hide_index=True,
        key="scan_rows",
        width="stretch",
        disabled=["detected_amount"],
        column_config={key: t("scan.column_" + key) for key in rows.columns},
    )
    st.session_state["scan_last_rows"] = edited.to_dict("records")
    if len(edited) != len(draft.lines):
        st.info(t("scan.match_rows"))
    selected = [st.session_state.get(f"scan_product_{i}", "") for i in range(len(draft.lines))]
    new_products = {}
    for index, choice in enumerate(selected):
        if choice != "__new__":
            continue
        st.subheader(t("scan.new_product_for", number=index + 1))
        suggested_name, base_id = suggested_product(draft.lines[index].raw_label)
        st.caption(t("scan.new_product_suggestion"))
        brand_type = st.selectbox(
            t("scan.brand_type"),
            ["", "NATIONAL", "MDD", "UNBRANDED", "ARTISANAL"],
            key=f"scan_new_tier_{index}",
        )
        suggested_id = f"{base_id}_{brand_type}" if base_id and brand_type else base_id
        id_key, previous_key = f"scan_new_id_{index}", f"scan_generated_id_{index}"
        if id_key in st.session_state and st.session_state[id_key] == st.session_state.get(previous_key):
            st.session_state[id_key] = suggested_id
        st.session_state[previous_key] = suggested_id
        cid = st.text_input(t("scan.canonical_id"), value=suggested_id, key=id_key)
        name = st.text_input(t("scan.product_name"), value=suggested_name, key=f"scan_new_name_{index}")
        group = st.text_input(t("scan.group_id"), key=f"scan_new_group_{index}")
        category = st.text_input(t("scan.category"), key=f"scan_new_category_{index}")
        unit = st.selectbox(t("scan.unit"), ["", "kg", "L", "unit"], key=f"scan_new_unit_{index}")
        factor = st.number_input(t("scan.factor"), min_value=0.0, value=0.0, key=f"scan_new_factor_{index}")
        new_products[index] = dict(
            canonical_id=cid,
            canonical_name=name,
            group_id=group,
            category=category,
            brand_type=brand_type,
            unit=unit,
            quantity_per_item=factor,
        )
    if st.button(t("scan.preview"), key="scan_preview"):
        from grocery_audit.scan_preview import make_preview

        preview, problems = make_preview(
            store,
            city,
            date_text,
            {
                "receipt_id": receipt_id,
                "gross_amount": gross,
                "discount_amount": discount,
                "net_amount": total_text,
                "loyalty_amount": loyalty,
            },
            edited.to_dict("records"),
            selected,
            new_products,
            data,
        )
        for problem in problems:
            st.warning(t(problem))
        st.json(preview, expanded=False)
        st.caption(t("scan.preview_note"))
