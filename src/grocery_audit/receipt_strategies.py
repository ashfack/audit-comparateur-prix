"""Stratégies de mise en forme du texte d'un ticket avant son interprétation."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


class ReceiptStrategy(Protocol):
    name: str

    def matches(self, lines: list[str]) -> bool: ...

    def prepare(self, lines: list[str]) -> list[str]: ...


@dataclass(frozen=True)
class ScaleReceipt:
    """Tickets de balance : nom, puis code / poids / prix au kilo / montant."""

    name: str = "scale"
    row = re.compile(
        r"^\s*\d{3,}\s+(\d+[.,]\d{3})\s+(\d+[.,]\d{2})\s+(\d+[.,]\d{2})\s*(?:€|EUR)?\s*$",
        re.I,
    )

    def pairs(self, lines):
        for index in range(1, len(lines)):
            match = self.row.fullmatch(lines[index])
            label = lines[index - 1].strip()
            if not match or not re.search(r"[A-Za-zÀ-ÿ]", label) or re.search(r"\d|€", label):
                continue
            weight, price, amount = (Decimal(value.replace(",", ".")) for value in match.groups())
            if weight <= 0 or price <= 0 or abs(weight * price - amount) > Decimal("0.05"):
                continue
            yield index, label, match.groups()

    def matches(self, lines):
        header = any(
            re.search(r"\bARTICLE\b", line, re.I) and re.search(r"\bKG\b", line, re.I) for line in lines
        )
        return header and next(self.pairs(lines), None) is not None

    def prepare(self, lines):
        result = list(lines)
        for index, label, (weight, price, amount) in self.pairs(lines):
            result[index - 1] = ""
            result[index] = f"{label} {weight}kg {price}€/kg {amount}"
        return [line for line in result if line]


@dataclass(frozen=True)
class StandardReceipt:
    name: str = "standard"

    def matches(self, lines):
        return True

    def prepare(self, lines):
        return lines


STRATEGIES: tuple[ReceiptStrategy, ...] = (ScaleReceipt(), StandardReceipt())


def select_strategy(lines: list[str]) -> ReceiptStrategy:
    return next(strategy for strategy in STRATEGIES if strategy.matches(lines))
