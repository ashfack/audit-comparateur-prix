"""Lecture Apps Script, export des données et état de chargement par session."""

import csv
import io
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from grocery_audit.config import APPS_SCRIPT_URL, NETWORK_TIMEOUT
from grocery_audit.data import DataError, normalize_master

CSV_FIELDS = (
    "ticket_id",
    "date",
    "store_brand",
    "store_city",
    "line_no",
    "raw_label",
    "canonical_id",
    "canonical_name",
    "category",
    "tier",
    "norm_qty",
    "unit",
    "gross_amount",
    "discount_amount",
    "net_amount",
    "loyalty_amount",
    "normalized_unit_price_ttc",
)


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
            raise DataError(
                "Réponse Drive invalide : JSON attendu. Vérifiez le déploiement Apps Script."
            ) from error
        except requests.RequestException as error:
            raise DataError(f"Lecture Drive impossible : {error}") from error
        if isinstance(payload, dict) and payload.get("error"):
            raise DataError(str(payload["error"]))
        return payload

    # Never use the executor as a context manager: __exit__ would wait after timeout.
    worker = ThreadPoolExecutor(max_workers=1)
    future = worker.submit(request)
    try:
        raw = future.result(timeout=timeout)
    except FutureTimeout:
        raise DataError(f"Délai de lecture Drive dépassé ({timeout:g} s). Réessayez.") from None
    finally:
        worker.shutdown(wait=False, cancel_futures=True)
    data, issues = normalize_master(raw)
    return dict(raw=raw, data=data, issues=issues)


def load_session(state, loader=None):
    """Retire les anciennes données AVANT de lancer la nouvelle requête."""
    state.pop("snapshot", None)
    state["source_error"] = None
    try:
        state["snapshot"] = (loader or fetch_master)()
        state["loaded_at"] = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y %H:%M:%S %Z")
    except (DataError, ValueError) as error:
        state["source_error"] = str(error)
        state.pop("loaded_at", None)


def export_csv(items):
    def cell(value):
        if isinstance(value, str) and re.match(r"\s*[=+@-]", value):
            return "'" + value
        return value

    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writerow(CSV_FIELDS)
    writer.writerows([[cell(item.get(key, "")) for key in CSV_FIELDS] for item in items])
    return output.getvalue().encode("utf-8-sig")
