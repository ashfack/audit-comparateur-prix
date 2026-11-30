import json
from concurrent.futures import TimeoutError as FutureTimeout
from unittest.mock import MagicMock

import pytest
import requests

from grocery_audit import source
from grocery_audit.data import DataError


def response(payload, status=200):
    result = requests.Response()
    result.status_code, result.url = status, "https://example.test/exec"
    result._content = payload.encode()
    result._content_consumed = True
    return result


def test_http_loading_and_cache_busting(raw, monkeypatch):
    get = MagicMock(return_value=response(json.dumps(raw)))
    monkeypatch.setattr(source.requests, "get", get)
    result = source.fetch_master("https://example.test/exec?existing=1")
    assert result["raw"] == raw
    assert len(result["data"]["tickets_history"]) == 2
    assert "existing=1&t=" in get.call_args.args[0]
    assert get.call_args.kwargs["timeout"] == 10


@pytest.mark.parametrize(
    "body,status,match",
    [
        ("{}", 403, "403"),
        ("<html>Login</html>", 200, "JSON"),
        ('{"error":"Accès refusé"}', 200, "Accès refusé"),
        ("{}", 200, "tickets_history"),
    ],
)
def test_http_and_schema_errors(body, status, match, monkeypatch):
    monkeypatch.setattr(source.requests, "get", lambda *a, **kw: response(body, status))
    with pytest.raises(DataError, match=match):
        source.fetch_master("https://example.test/exec")


def test_network_error(monkeypatch):
    def unavailable(*args, **kwargs):
        raise requests.ConnectionError("Hors connexion")

    monkeypatch.setattr(source.requests, "get", unavailable)
    with pytest.raises(DataError, match="Hors connexion"):
        source.fetch_master("https://example.test/exec")


def test_overall_deadline_does_not_wait_for_a_stalled_worker(monkeypatch):
    worker = MagicMock()
    worker.submit.return_value.result.side_effect = FutureTimeout()
    monkeypatch.setattr(source, "ThreadPoolExecutor", lambda **kwargs: worker)
    with pytest.raises(DataError, match="Délai"):
        source.fetch_master(timeout=2)
    worker.submit.return_value.result.assert_called_once_with(timeout=2)
    worker.shutdown.assert_called_once_with(wait=False, cancel_futures=True)


def test_failed_refresh_cannot_keep_old_data():
    state = dict(snapshot={"raw": "ancien"}, loaded_at="hier")

    def fail():
        assert "snapshot" not in state
        raise DataError("Panne Drive")

    source.load_session(state, fail)
    assert state == {"source_error": "Panne Drive"}
    source.load_session(state, lambda: {"raw": "nouveau"})
    assert state["snapshot"] == {"raw": "nouveau"}
    assert state["source_error"] is None
    assert "loaded_at" in state
