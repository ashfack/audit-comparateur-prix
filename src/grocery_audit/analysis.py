"""Calculs purs sur les objets métier."""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from unicodedata import combining, normalize

from grocery_audit.models import (
    Amounts,
    ComparedProduct,
    Dashboard,
    Master,
    Observation,
    SelectedLine,
    SelectedReceipt,
    StoreSummary,
    TicketLine,
)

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


def filter_choices(data: Master):
    items = [item for ticket in data.receipts for item in ticket.items]
    return {
        "store": sorted({ticket.store_brand for ticket in data.receipts}, key=french_order),
        "month": sorted({ticket.purchase_date[:7] for ticket in data.receipts}),
        "category": sorted({item.category for item in items}, key=french_order),
        "brand_type": sorted({item.brand_type for item in items}, key=french_order),
    }


def line_totals(items: list[TicketLine] | tuple[TicketLine, ...]) -> Amounts:
    return Amounts(*(money_sum(getattr(item, field) for item in items) for field in AMOUNTS.values()))


def select_data(data: Master, filters):
    tickets, items = [], []
    whole = filters["category"] == filters["brand_type"] == "ALL"
    for ticket in data.receipts:
        if filters["store"] not in ("ALL", ticket.store_brand):
            continue
        if filters["month"] != "ALL" and not ticket.purchase_date.startswith(filters["month"]):
            continue
        lines = tuple(
            item
            for item in ticket.items
            if all(filters[key] in ("ALL", getattr(item, key)) for key in ("category", "brand_type"))
        )
        if not lines:
            continue
        active = [item for item in lines if not item.is_voided]
        items.extend(SelectedLine(item, ticket) for item in active)
        totals = (
            Amounts(*(getattr(ticket, field) for field in AMOUNTS.values())) if whole else line_totals(active)
        )
        tickets.append(SelectedReceipt(ticket, lines, totals))
    basis = (
        "Montants déclarés des tickets ; le brut et les déductions peuvent inclure des annulations."
        if whole
        else "Montants des lignes actives correspondant aux catégories et gammes sélectionnées."
    )
    return tickets, items, basis


def dashboard(tickets: list[SelectedReceipt]) -> Dashboard:
    totals = Amounts(*(money_sum(getattr(ticket.totals, field) for ticket in tickets) for field in AMOUNTS))
    count = len(tickets)
    return Dashboard(
        count,
        totals.gross,
        totals.discount,
        totals.net,
        totals.cashback,
        money_sum([totals.net, -totals.cashback]),
        money_sum([totals.discount, totals.cashback]),
        totals.discount / totals.gross * 100 if totals.gross > 0 else 0,
        totals.gross / count if count else 0,
        totals.net / count if count else 0,
    )


def group_money(rows: list[SelectedLine], key: str, amount: str):
    groups = defaultdict(int)
    for row in rows:
        groups[getattr(row.line, key)] += cents(getattr(row.line, amount))
    return sorted(((key, value / 100) for key, value in groups.items()), key=lambda pair: -pair[1])


def summarize_stores(tickets: list[SelectedReceipt]) -> list[StoreSummary]:
    stores = defaultdict(list)
    for ticket in tickets:
        stores[ticket.receipt.store_brand].append(ticket)
    result = []
    for store, entries in stores.items():
        result.append(
            StoreSummary(
                store,
                len(entries),
                sum(not i.is_voided for e in entries for i in e.items),
                *(money_sum(getattr(e.totals, field) for e in entries) for field in AMOUNTS),
            )
        )
    return sorted(result, key=lambda row: -row.net)


def unit_price(item: TicketLine, mode: str):
    if mode == "gross":
        return item.gross_amount / item.total_quantity
    if mode == "effective":
        return max(0, money_sum([item.net_amount, -item.loyalty_amount])) / item.total_quantity
    return item.net_price_per_unit


def compare_prices(
    data: Master, items: list[SelectedLine], *, mode="net", unit="ALL", only_multi=False, search=""
):
    groups = {}
    for selected in items:
        item, ticket = selected.line, selected.receipt
        if item.is_voided or item.total_quantity <= 0 or (unit != "ALL" and item.unit != unit_name(unit)):
            continue
        key = item.canonical_id, item.unit
        groups.setdefault(key, []).append(
            (
                selected,
                Observation(
                    ticket.receipt_id,
                    ticket.purchase_date,
                    ticket.store_brand,
                    ticket.store_city,
                    item.raw_label,
                    float(
                        Decimal.from_float(float(unit_price(item, mode))).quantize(
                            Decimal("0.001"), rounding=ROUND_HALF_UP
                        )
                    ),
                ),
            )
        )
    products = []
    for key, group in groups.items():
        item = group[0][0].line
        observations = tuple(sorted((pair[1] for pair in group), key=lambda row: row.unit_price))
        low, high = observations[0].unit_price, observations[-1].unit_price
        product = data.products.get(key[0])
        group_id = product.group_id if product else "GRP_MISC"
        values = [item.canonical_name, item.canonical_id, group_id]
        values += [value for row in observations for value in (row.store_brand, row.raw_label)]
        if (only_multi and len(observations) < 2) or not matches(search, values):
            continue
        products.append(
            ComparedProduct(
                item.canonical_id,
                item.canonical_name,
                item.category,
                item.brand_type,
                group_id,
                key[1],
                observations,
                low,
                high,
                (high - low) / low * 100 if low > 0 else 0,
                len({row.store_brand for row in observations}),
            )
        )
    return sorted(products, key=lambda row: (-row.spread_pct, -len(row.observations)))
