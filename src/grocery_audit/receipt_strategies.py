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

    shifted_label = re.compile(
        r"^(.+?)\s+(?:(\d+[.,]\d{3})\s+)?(\d+[.,]\d{2})\s+(\d+[.,]\d{2})\s*(?:€|EUR)?\s*$",
        re.I,
    )
    shifted_code = re.compile(r"^\s*\d{3,}(?:\s+(\d+[.,]\d{3}))?\s*$")

    @staticmethod
    def valid(label, weight, price, amount):
        if not re.search(r"[A-Za-zÀ-ÿ]", label) or "€" in label:
            return False
        weight, price, amount = (Decimal(value.replace(",", ".")) for value in (weight, price, amount))
        return weight > 0 and price > 0 and abs(weight * price - amount) <= Decimal("0.05")

    def pairs(self, lines):
        for index in range(1, len(lines)):
            previous, current = lines[index - 1].strip(), lines[index].strip()
            row = self.row.fullmatch(current)
            if row and self.valid(previous, *row.groups()):
                yield index, previous, row.groups()
                continue
            label, code = self.shifted_label.fullmatch(previous), self.shifted_code.fullmatch(current)
            if not label or not code:
                continue
            name, left_weight, price, amount = label.groups()
            right_weight = code.group(1)
            # Le poids doit figurer une seule fois : ne pas inventer une valeur ambiguë.
            if bool(left_weight) == bool(right_weight):
                continue
            weight = left_weight or right_weight
            if self.valid(name, weight, price, amount):
                yield index, name, (weight, price, amount)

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
