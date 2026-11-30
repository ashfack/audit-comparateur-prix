"""Calculs purs, sans dépendance à Streamlit ni au réseau."""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from unicodedata import combining, normalize

DEFAULT_FILTERS = dict(store="ALL", month="ALL", category="ALL", brand_type="ALL")
AMOUNTS = dict(gross="gross_amount", discount="discount_amount", net="net_amount", cashback="loyalty_amount")


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money_sum(values):
    return sum(cents(value) for value in values) / 100


def unit_name(value):
    return str(value or "").strip()


def matches(query, values):
    query = query.lower().strip()
    return not query or any(query in str(value if value is not None else "").lower() for value in values)


def french_order(value):
    return "".join(char for char in normalize("NFKD", value.casefold()) if not combining(char))


def filter_choices(data):
    tickets = data["receipts"]
    items = [item for ticket in tickets for item in ticket["items"]]
    return {
        "store": sorted({ticket["store_brand"] for ticket in tickets}, key=french_order),
        "month": sorted({ticket["purchase_date"][:7] for ticket in tickets}),
        "category": sorted({item["category"] for item in items}, key=french_order),
        "brand_type": sorted({item["brand_type"] for item in items}, key=french_order),
    }


def line_totals(items):
    return {key: money_sum(item[field] for item in items) for key, field in AMOUNTS.items()}


def select_data(data, filters):
    """Enseigne/mois : tickets déclarés ; catégorie/gamme : lignes actives."""
    tickets, items = [], []
    whole = filters["category"] == filters["brand_type"] == "ALL"
    for ticket in data["receipts"]:
        if filters["store"] not in ("ALL", ticket["store_brand"]):
            continue
        if filters["month"] != "ALL" and not ticket["purchase_date"].startswith(filters["month"]):
            continue
        lines = [
            item
            for item in ticket["items"]
            if all(filters[key] in ("ALL", item[key]) for key in ("category", "brand_type"))
        ]
        if not lines:
            continue
        active = [item for item in lines if not item["is_voided"]]
        context = {key: ticket[key] for key in ("receipt_id", "purchase_date", "store_brand", "store_city")}
        items.extend({**item, **context} for item in active)
        totals = {key: ticket[field] for key, field in AMOUNTS.items()} if whole else line_totals(active)
        tickets.append({**ticket, "filtered_items": lines, **{f"filtered_{k}": v for k, v in totals.items()}})
    basis = (
        "Montants déclarés des tickets ; le brut et les déductions peuvent inclure des annulations."
        if whole
        else "Montants des lignes actives correspondant aux catégories et gammes sélectionnées."
    )
    return tickets, items, basis


def dashboard(tickets):
    totals = {key: money_sum(ticket[f"filtered_{key}"] for ticket in tickets) for key in AMOUNTS}
    count = len(tickets)
    return {
        "totalTickets": count,
        "totalGross": totals["gross"],
        "totalDiscount": totals["discount"],
        "totalNet": totals["net"],
        "totalCashback": totals["cashback"],
        "realNetCost": money_sum([totals["net"], -totals["cashback"]]),
        "totalSaved": money_sum([totals["discount"], totals["cashback"]]),
        "discountRate": totals["discount"] / totals["gross"] * 100 if totals["gross"] > 0 else 0,
        "avgGross": totals["gross"] / count if count else 0,
        "avgNet": totals["net"] / count if count else 0,
    }


def group_money(rows, key, amount):
    groups = defaultdict(int)
    for row in rows:
        groups[row[key]] += cents(row[amount])
    return sorted(((key, value / 100) for key, value in groups.items()), key=lambda pair: -pair[1])


def summarize_stores(tickets):
    stores = {}
    for ticket in tickets:
        row = stores.setdefault(
            ticket["store_brand"],
            dict(store=ticket["store_brand"], tickets=0, lines=0, **dict.fromkeys(AMOUNTS, 0)),
        )
        row["tickets"] += 1
        row["lines"] += sum(not item["is_voided"] for item in ticket["filtered_items"])
        for key in AMOUNTS:
            row[key] = money_sum([row[key], ticket[f"filtered_{key}"]])
    return sorted(stores.values(), key=lambda row: -row["net"])


def unit_price(item, mode):
    if mode == "gross":
        return item["gross_amount"] / item["total_quantity"]
    if mode == "effective":
        return max(0, money_sum([item["net_amount"], -item["loyalty_amount"]])) / item["total_quantity"]
    return item["net_price_per_unit"]


def compare_prices(data, items, *, mode="net", unit="ALL", only_multi=False, search=""):
    """Observations historiques par ligne ; les promotions ne sont pas moyennées."""
    catalog = data["products"]
    groups = {}
    for item in items:
        if (
            item["is_voided"]
            or item["total_quantity"] <= 0
            or (unit != "ALL" and unit_name(item["unit"]) != unit_name(unit))
        ):
            continue
        key = item["canonical_id"], unit_name(item["unit"])
        product = groups.setdefault(
            key,
            {
                **{
                    field: item[field]
                    for field in ("canonical_id", "canonical_name", "category", "brand_type")
                },
                "group_id": catalog.get(key[0], {}).get("group_id", "GRP_MISC"),
                "unit": key[1],
                "observations": [],
            },
        )
        product["observations"].append(
            {
                **{
                    field: item[field]
                    for field in ("receipt_id", "purchase_date", "store_brand", "store_city", "raw_label")
                },
                "unit_price": float(
                    Decimal.from_float(float(unit_price(item, mode))).quantize(
                        Decimal("0.001"), rounding=ROUND_HALF_UP
                    )
                ),
            }
        )
    products = []
    for product in groups.values():
        observations = sorted(product["observations"], key=lambda row: row["unit_price"])
        low, high = observations[0]["unit_price"], observations[-1]["unit_price"]
        values = [product[field] for field in ("canonical_name", "canonical_id", "group_id")]
        values += [value for row in observations for value in (row["store_brand"], row["raw_label"])]
        if (only_multi and len(observations) < 2) or not matches(search, values):
            continue
        products.append(
            {
                **product,
                "observations": observations,
                "minPrice": low,
                "maxPrice": high,
                "spreadPct": (high - low) / low * 100 if low > 0 else 0,
                "distinctStores": len({row["store_brand"] for row in observations}),
            }
        )
    return sorted(products, key=lambda row: (-row["spreadPct"], -len(row["observations"])))
