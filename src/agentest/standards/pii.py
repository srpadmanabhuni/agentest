"""Personal-data values shared by the privacy pack and the opt-in NT-058/NT-059 checks.

Kept apart from both so neither imports the other (the packs import rules, and rules loads the new-test modules).
"""
from __future__ import annotations

from agentest.standards.expr import PII_RX, card_numbers, luhn_ok

SENSITIVE = {"email": PII_RX["email"], "phone": PII_RX["phone"], "ssn": PII_RX["ssn"], "card": PII_RX["card"]}


def hits(kind: str, text: str) -> list[str]:
    """Matches of one sensitive kind; a card-shaped number counts only when it passes the Luhn check (an order or
    tracking number of 16 digits is not a card)."""
    if kind == "card":
        return [v for v in card_numbers(text) if luhn_ok(v)]
    return [m.group(0) for m in SENSITIVE[kind].finditer(text)]


def sensitive_kinds(text: object) -> set[str]:
    t = str(text or "")
    return {k for k in SENSITIVE if hits(k, t)}


def sensitive_values(text: object) -> set[str]:
    """Email, phone, SSN and card values in text; a card-shaped number counts only when it passes the Luhn check."""
    t = str(text or "")
    return {v for k in SENSITIVE for v in hits(k, t)}
