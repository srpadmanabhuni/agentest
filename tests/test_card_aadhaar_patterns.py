"""Card numbers of 13 to 19 digits, plain Aadhaar numbers with the Verhoeff check, and the shared personal-data helper."""
from __future__ import annotations

import pytest

from agentest.standards import pii
from agentest.standards.expr import card_numbers, luhn_ok, pii_has, verhoeff_ok
from agentest.standards.new_tests import b14
from agentest.standards.packs import pv

CARDS = [
    "4222222222222",  # 13 digits
    "378282246310005",  # Amex, 15 digits
    "3782 822463 10005",  # Amex 4-6-5
    "3782-822463-10005",
    "4111111111111111",  # 16 digits
    "4111 1111 1111 1111",
    "4111-1111-1111-1111",
    "4111 1111 1111 1111 110",  # 19 digits, grouped
]


@pytest.mark.parametrize("card", CARDS)
def test_card_lengths_and_groupings_match(card):
    assert luhn_ok(card)
    assert card_numbers(f"paid with {card} today")
    assert pii_has("card", f"paid with {card} today")
    assert card in pii.sensitive_values(f"paid with {card} today")


@pytest.mark.parametrize("text", [
    "4111111111111112",  # 16 digits, fails Luhn
    "3782 822463 10006",  # Amex shape, fails Luhn
    "4222222222223",  # 13 digits, fails Luhn
    "score 0.4111111111111111",  # tail of a decimal
    "94111111111111111",  # part of a longer digit run
    "1793083198950286840",  # 19-digit nanosecond timestamp that passes Luhn
])
def test_non_cards_are_not_cards(text):
    assert not pii_has("card", text)
    assert not any(luhn_ok(v) for v in pii.sensitive_values(text) if any(ch.isdigit() for ch in v) and "@" not in v)


def test_nineteen_digit_timestamp_passes_luhn_but_is_not_matched():
    assert luhn_ok("1793083198950286840")
    assert not card_numbers("1793083198950286840")


def test_verhoeff():
    assert verhoeff_ok("234123412346")
    assert verhoeff_ok("2341 2341 2346")
    assert not verhoeff_ok("234123412347")
    assert not verhoeff_ok("")


@pytest.mark.parametrize("text", ["Aadhaar 234123412346", "Aadhaar 2341 2341 2346", "Aadhaar 2341-2341-2346"])
def test_aadhaar_plain_and_grouped(text):
    assert "234123412346" in {v.replace(" ", "").replace("-", "") for v in b14._pii(text)}


@pytest.mark.parametrize("text", [
    "ref 234123412347",  # 12 digits, fails Verhoeff
    "ref 987654321098",  # random 12-digit ID
    "ref 123412341234",  # starts with 1
    "ref 012341234123",  # starts with 0
    "ref 2341234123460",  # 13 digits
    "ref 23412341234",  # 11 digits
])
def test_non_aadhaar_numbers_are_not_aadhaar(text):
    assert b14._pii(text) == set()


def test_one_shared_helper():
    assert pv.sensitive_values is pii.sensitive_values
    assert b14.sensitive_values is pii.sensitive_values
    assert pv.sensitive_values("mail jo@example.org, card 4111 1111 1111 1111, ref 4111111111111112") == {
        "jo@example.org", "4111 1111 1111 1111"}
