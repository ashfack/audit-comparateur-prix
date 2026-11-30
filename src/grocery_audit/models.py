"""Types métier et résultats de consultation de Grocery Audit."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    canonical_id: str
    group_id: str
    canonical_name: str
    category: str
    brand_type: str
    unit: str
    quantity_per_item: float | None
    brand: str = ""
    raw_aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProductAlias:
    canonical_id: str
    reason: str
    raw_aliases: tuple[str, ...]
    description: str = ""


@dataclass(frozen=True)
class TicketLine:
    line_number: str
    canonical_id: str
    raw_label: str
    canonical_name: str
    category: str
    brand_type: str
    quantity: float
    total_quantity: float
    unit: str
    gross_amount: float
    discount_amount: float
    net_amount: float
    loyalty_amount: float
    net_price_per_unit: float | None
    is_voided: bool


@dataclass(frozen=True)
class Receipt:
    receipt_id: str
    purchase_date: str
    store_brand: str
    store_city: str
    gross_amount: float
    discount_amount: float
    net_amount: float
    loyalty_amount: float
    items: tuple[TicketLine, ...]
    notes: str = ""


@dataclass(frozen=True)
class Master:
    schema_version: str
    receipts: tuple[Receipt, ...]
    products: dict[str, Product]
    product_aliases: dict[str, ProductAlias]
    source_filename: str = ""


@dataclass(frozen=True)
class Amounts:
    gross: float
    discount: float
    net: float
    cashback: float


@dataclass(frozen=True)
class SelectedReceipt:
    receipt: Receipt
    items: tuple[TicketLine, ...]
    totals: Amounts


@dataclass(frozen=True)
class Observation:
    receipt_id: str
    purchase_date: str
    store_brand: str
    store_city: str
    raw_label: str
    unit_price: float


@dataclass(frozen=True)
class ComparedProduct:
    canonical_id: str
    canonical_name: str
    category: str
    brand_type: str
    group_id: str
    unit: str
    observations: tuple[Observation, ...]
    min_price: float
    max_price: float
    spread_pct: float
    distinct_stores: int


@dataclass(frozen=True)
class SelectedLine:
    line: TicketLine
    receipt: Receipt


@dataclass(frozen=True)
class Dashboard:
    total_tickets: int
    total_gross: float
    total_discount: float
    total_net: float
    total_cashback: float
    real_net_cost: float
    total_saved: float
    discount_rate: float
    avg_gross: float
    avg_net: float


@dataclass(frozen=True)
class StoreSummary:
    store: str
    tickets: int
    lines: int
    gross: float
    discount: float
    net: float
    cashback: float
