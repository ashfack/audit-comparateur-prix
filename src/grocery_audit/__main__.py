"""Diagnostic développeur hors interface : python -m grocery_audit fichier.json."""

import argparse
from dataclasses import asdict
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
    names = {
        "total_tickets": "totalTickets",
        "total_gross": "totalGross",
        "total_discount": "totalDiscount",
        "total_net": "totalNet",
        "total_cashback": "totalCashback",
        "real_net_cost": "realNetCost",
        "total_saved": "totalSaved",
        "discount_rate": "discountRate",
        "avg_gross": "avgGross",
        "avg_net": "avgNet",
    }
    totals = {names[key]: value for key, value in asdict(dashboard(tickets)).items()}
    print(
        json.dumps(
            dict(tickets=len(tickets), active_lines=len(items), totals=totals, issues=issues),
            ensure_ascii=False,
            indent=2,
        )
    )
except (OSError, DataError, json.JSONDecodeError) as error:
    parser.exit(1, str(error) + "\n")
