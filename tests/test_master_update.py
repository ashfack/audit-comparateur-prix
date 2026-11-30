from copy import deepcopy
from unittest.mock import Mock, patch

import pytest

from grocery_audit.master_update import append_receipt
from grocery_audit.source import save_master


def test_append_preserves_source_and_recalculates_summary(raw):
    before = deepcopy(raw)
    source = deepcopy(raw)
    source["_fetch_log"] = {"transient": True}
    source["custom_metadata"] = {"preserve": 42}
    ticket = deepcopy(raw["receipts"][0])
    ticket["receipt_id"] = 3
    ticket["status"] = "DRAFT"
    result = append_receipt(source, {"receipt": ticket, "new_products": {}})
    assert raw == before and "_fetch_log" not in result
    assert result["custom_metadata"] == {"preserve": 42}
    assert result["receipts"][-1]["status"] == "VALIDATED"
    assert result["summary"]["receipt_count"] == 3
    assert result["summary"]["gross_amount"] == 79.87
    assert source["receipts"] == raw["receipts"]


def test_reject_duplicate_and_unresolved_product(raw):
    receipt = deepcopy(raw["receipts"][0])
    with pytest.raises(ValueError, match="duplicate_receipt"):
        append_receipt(raw, {"receipt": receipt, "new_products": {}})
    receipt["receipt_id"] = 3
    receipt["items"][0]["canonical_id"] = "UNKNOWN"
    with pytest.raises(ValueError, match="unknown_product"):
        append_receipt(raw, {"receipt": receipt, "new_products": {}})


def test_write_requires_server_confirmation():
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.json.return_value = {"error": "denied"}
    with patch("grocery_audit.source.requests.post", return_value=response):
        with pytest.raises(RuntimeError, match="rejected"):
            save_master({}, "secret", url="https://example.test")
        response.json.return_value = {"status": "ok"}
        save_master({}, "secret", url="https://example.test")


def test_write_classifies_refusal_and_timeout_without_exposing_token():
    import requests
    from grocery_audit.source import WriteError

    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.json.return_value = {"error": "Écriture non autorisée."}
    with patch("grocery_audit.source.requests.post", return_value=response):
        with pytest.raises(WriteError, match="unauthorized") as captured:
            save_master({}, "secret-to-hide", url="https://example.test")
        assert "secret-to-hide" not in str(captured.value)
    with patch("grocery_audit.source.requests.post", side_effect=requests.Timeout("timeout")):
        with pytest.raises(WriteError, match="timeout"):
            save_master({}, "secret-to-hide", url="https://example.test")


def test_write_error_displays_redacted_server_detail():
    from grocery_audit.source import WriteError

    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.json.return_value = {
        "error": "Erreur lors de l’écriture du master JSON.",
        "details": "Refus secret-to-hide",
    }
    with patch("grocery_audit.source.requests.post", return_value=response):
        with pytest.raises(WriteError) as caught:
            save_master({}, "secret-to-hide", url="https://example.test")
    assert caught.value.reason == "server"
    assert caught.value.detail == "Refus [masqué]"
