"""Lecture Apps Script et état de chargement par session."""

import time
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from grocery_audit.config import APPS_SCRIPT_URL, NETWORK_TIMEOUT
from grocery_audit.data import DataError, normalize_master


def fetch_master(url=None, *, timeout=NETWORK_TIMEOUT):
    """Une échéance totale couvre le réseau et le décodage ; aucun repli sur disque."""
    url = url or APPS_SCRIPT_URL
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query["t"] = str(time.time_ns())
    endpoint = urlunsplit(parts._replace(query=urlencode(query)))

    def request():
        try:
            with requests.get(
                endpoint, timeout=min(timeout, 10), headers={"Cache-Control": "no-cache"}
            ) as response:
                response.raise_for_status()
                payload = response.json()
        except requests.exceptions.JSONDecodeError as error:
            raise DataError.from_template("errors.invalid_drive_response") from error
        except requests.RequestException as error:
            raise DataError.from_template("errors.could_not_load_drive_data", error=str(error)) from error
        if isinstance(payload, dict) and payload.get("error"):
            raise DataError(str(payload["error"]))
        return payload

    # Never use the executor as a context manager: __exit__ would wait after timeout.
    worker = ThreadPoolExecutor(max_workers=1)
    future = worker.submit(request)
    try:
        raw = future.result(timeout=timeout)
    except FutureTimeout:
        raise DataError.from_template("errors.drive_timeout", timeout=timeout) from None
    finally:
        worker.shutdown(wait=False, cancel_futures=True)
    data, issues = normalize_master(raw)
    return dict(data=data, issues=issues)


def load_session(state, loader=None):
    """Retire les anciennes données AVANT de lancer la nouvelle requête."""
    state.pop("snapshot", None)
    state["source_error"] = None
    state.pop("source_error_translation", None)
    try:
        state["snapshot"] = (loader or fetch_master)()
        state["loaded_at"] = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y %H:%M:%S %Z")
    except (DataError, ValueError) as error:
        state["source_error"] = str(error)
        if isinstance(error, DataError) and hasattr(error, "template"):
            state["source_error_translation"] = {"template": error.template, "params": error.params}
        state.pop("loaded_at", None)
