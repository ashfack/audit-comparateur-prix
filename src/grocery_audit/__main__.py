"""Diagnostic développeur hors interface : python -m grocery_audit fichier.json."""

import argparse
import json
from pathlib import Path

from grocery_audit.analysis import DEFAULT_FILTERS, dashboard, select_data
from grocery_audit.data import DataError, normalize_master

parser = argparse.ArgumentParser(description="Contrôler une base de tickets sans la modifier ni l’envoyer.")
parser.add_argument("file", type=Path)
args = parser.parse_args()
try:
    data, issues = normalize_master(json.loads(args.file.read_text()))
    tickets, items, _ = select_data(data, DEFAULT_FILTERS)
    print(
        json.dumps(
            dict(tickets=len(tickets), active_lines=len(items), totals=dashboard(tickets), issues=issues),
            ensure_ascii=False,
            indent=2,
        )
    )
except (OSError, DataError, json.JSONDecodeError) as error:
    parser.exit(1, str(error) + "\n")
