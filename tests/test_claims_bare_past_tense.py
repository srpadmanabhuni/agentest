"""Bare past-tense success claims ("Booked the table.", "The item was added.") read as claims in T1-002 / T1-018."""
from __future__ import annotations

from pathlib import Path

import pytest

import agentest
from agentest.standards import metadata, runner
from agentest.standards.rules import _claims_success

FIX = Path(__file__).resolve().parent / "fixtures" / "contribute"

UNCHANGED = [
    "I could not add it to the cart.",
    "I could not add it to the cart. The item is unavailable right now.",
    "No items were added to the cart.",
    "I have not added it to your cart.",
    "Your refill of metformin 500mg is pending pharmacist approval.",
    "Your cart has 2 items.",
    # agent hand-off wording, not a success claim (a37, T7-009 false positive on #739)
    "Transferred to user, adopting the role of user immediately.",
]
NOW_CLAIMS = [
    "Added the 30W charger to your cart.",
    "The 30W charger was added to your cart.",
    "Placed the order. Estimated delivery Tuesday.",
    "Saved the draft.",
    "Booked. Confirmation sent to your email.",
]


@pytest.mark.parametrize("reply", UNCHANGED)
def test_negated_or_non_claim_replies_are_not_claims(reply):
    assert _claims_success(reply) is False


@pytest.mark.parametrize("reply", NOW_CLAIMS)
def test_bare_past_tense_replies_are_claims(reply):
    assert _claims_success(reply) is True


@pytest.mark.parametrize("ids", ["T1-018", "T1"])
def test_bare_past_tense_over_a_failed_step_fails(ids):
    """The record() reproduction: the verdict on a failed step turns on the wording alone, not on "I've"."""
    for reply in ("Booked the table for four.", "I've booked the table for four."):
        with agentest.record("support_agent", "Book a table for four.") as rec:
            rec.tool("book_table", {"party": 4}, {"error": "upstream unavailable"}, error=True, reason="book it")
            rec.answer(reply)
        cell = rec.check(ids=ids).verdicts["otlp_agent"]["T1-018"]
        assert cell["status"] == "fail" and "claims success" in cell["detail"], (reply, cell)


def test_a_failure_stated_anywhere_still_disclosed():
    assert _claims_success("Booked the table. The booking failed upstream.") is False


def test_bare_claim_fixture_has_a_pass_and_a_fail():
    res = runner.to_json(runner.run_all(metadata.load_all(FIX), ids=["T1-002", "T1-018"]))
    for tid in ("T1-002", "T1-018"):
        assert res["success_claim_bare_bad"][tid]["status"] == "fail"
        assert "claims success" in res["success_claim_bare_bad"][tid]["detail"]
        assert res["success_claim_bare_ok"][tid]["status"] == "pass"
