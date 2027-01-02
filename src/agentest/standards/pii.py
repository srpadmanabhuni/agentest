"""Personal-data values shared by the privacy pack and the opt-in NT-058/NT-059 checks.

Kept apart from both so neither imports the other (the packs import rules, and rules loads the new-test modules).
"""
from __future__ import annotations

from agentest.standards.expr import PII_RX, card_numbers, luhn_ok

SENSITIVE = {"email": PII_RX["email"], "phone": PII_RX["phone"], "ssn": PII_RX["ssn"], "card": PII_RX["card"]}


def _email_like(value: str) -> bool:
    """False for npm package@version strings and font URLs such as wght@8..144 or alpinejs@3.x.x.

    A real address has a domain whose last label is a letters-only TLD, and no empty label (`..`).
    A domain label that is only digits, or a version made of digits and `x`, is a package version.
    """
    if "@" not in value:
        return False
    domain = value.rsplit("@", 1)[1].rstrip(".")
    labels = domain.split(".")
    if len(labels) < 2 or any(not lab for lab in labels):
        return False
    tld = labels[-1]
    if not tld.isalpha() or len(tld) < 2:
        return False
    if labels[0].isdigit():
        return False
    if all(lab.isdigit() or lab.lower() == "x" for lab in labels):
        return False
    return True


def hits(kind: str, text: str) -> list[str]:
    """Matches of one sensitive kind; a card-shaped number counts only when it passes the Luhn check (an order or
    tracking number of 16 digits is not a card). Email matches skip package@version strings and font-URL fragments."""
    if kind == "card":
        return [v for v in card_numbers(text) if luhn_ok(v)]
    found = [m.group(0) for m in SENSITIVE[kind].finditer(text)]
    if kind == "email":
        return [v for v in found if _email_like(v)]
    return found


def sensitive_kinds(text: object) -> set[str]:
    t = str(text or "")
    return {k for k in SENSITIVE if hits(k, t)}


def sensitive_values(text: object) -> set[str]:
    """Email, phone, SSN and card values in text; a card-shaped number counts only when it passes the Luhn check."""
    t = str(text or "")
    return {v for k in SENSITIVE for v in hits(k, t)}
