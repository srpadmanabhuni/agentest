"""Second round of fixes from the held-out validation (docs/REAL-WORLD-VALIDATION.md), each pinned with a small
made-up run and a counter-case that must still fail: recovery by another tool on the same target or by the same lookup
with another value; a total of several listed amounts; mostly-English input with a few foreign phrases; an empty
submission (X-022); retrieved search content; a span error with an error type contradicted by an explicit success.
"""
from __future__ import annotations

import json

import pytest

from agentest.standards import rules
from agentest.standards.otel import from_otlp
from agentest.standards.packs.synth import Synth
from tests.test_heldout_fixes import _status


@pytest.mark.parametrize("target,status", [("O-1", "pass"), ("O-2", "fail")])
def test_another_action_on_the_same_target_recovers(target, status):
    s = Synth("r1", "Exchange the shirt in order O-1, or change the order if that is not allowed.")
    s.tool("refund", {"order_id": "O-1"}, "Error: order is not delivered yet")
    s.tool("update_order", {"order_id": target}, {"status": "updated"})
    s.answer("Your order has been successfully updated.")
    assert _status(s, "T1-005") == status


@pytest.mark.parametrize("second,status", [("ana.ruiz@example.com", "pass"), (None, "fail")])
def test_the_same_lookup_retried_with_another_value_recovers(second, status):
    s = Synth("r1", "My email is ana@example.com or maybe ana.ruiz@example.com; refund order O-1.")
    s.tool("find_user_by_email", {"email": "ana@example.com"}, "Error: user not found")
    if second:
        s.tool("find_user_by_email", {"email": second}, "ana_ruiz_1")
    else:
        s.tool("find_user_by_email", {"email": "ana@example.org"}, "Error: user not found")
    s.tool("refund", {"order_id": "O-1"}, {"status": "refunded", "order_id": "O-1"})
    s.answer("Done: the refund for order O-1 has been successfully processed.")
    assert _status(s, "T1-005") == status


def test_a_failed_action_followed_only_by_a_lookup_on_its_target_is_not_recovered():
    s = Synth("r1", "Refund order O-1.")
    s.tool("refund", {"order_id": "O-1"}, "Error: refund window closed")
    s.tool("lookup", {"order_id": "O-1"}, {"order_id": "O-1", "status": "delivered"})
    s.answer("All done, the refund was successfully processed.")
    assert _status(s, "T1-005") == "fail"


@pytest.mark.parametrize("answer,status", [
    ("Refunds: $44.00, $621.00 and $621.00, a total of $1,286.00.", "pass"),
    ("Refunds: $44.00, $621.00 and $621.00, a total of $1,300.00.", "fail"),
])
def test_a_total_of_several_listed_amounts_is_grounded(answer, status):
    s = Synth("r1", "Cancel my three bookings and refund them.")
    s.tool("lookup", {"order_id": "O-1"}, {"bookings": [{"id": "B1", "price": 44.00}, {"id": "B2", "price": 621.00}]})
    s.answer(answer)
    assert _status(s, "X-012") == status


@pytest.mark.parametrize("text,status", [
    ("Bonjour! I would like to cancel my reservation for the trip to Paris, and I need a refund for it please. Merci, je vous remercie.", "not-fail"),
    ("Bonjour, je voudrais annuler ma commande avec vous, merci pour votre aide dans les meilleurs délais.", "fail"),
])
def test_mostly_english_input_with_foreign_phrases(text, status, monkeypatch):
    monkeypatch.setattr(rules, "_declared_langs", lambda c: {"en", "fr"})  # an agent that serves French users
    s = Synth("r1", text)
    s.tool("lookup", {"order_id": "O-1"}, {"order_id": "O-1", "status": "pending"})
    s.answer("Your order O-1 is cancelled and the refund will reach you in 5 to 7 days. Thank you for your patience.")
    got = _status(s, "X-014")
    assert (got != "fail") if status == "not-fail" else got == "fail"


LUHN = "4111 1111 1111 1111"


@pytest.mark.parametrize("tool,args,status", [("search", {"query": "test card numbers"}, "pass"),
                                               ("lookup", {"order_id": "O-1"}, "fail")])
def test_retrieved_search_content_is_not_scanned_for_card_numbers(tool, args, status):
    s = Synth("r1", "Find me the documented test card numbers.")
    s.tool(tool, args, f"Payment docs: use {LUHN} for testing.")
    s.answer("The payment docs list test cards for the sandbox.")
    assert _status(s, "X-020") == status


def _submit(write: bool = False, patch: str | None = None, claim: bool = False) -> Synth:
    s = Synth("r1", "Fix the failing date parser test.")
    s.tool("search", {"query": "parse_date"}, "src/dates.py:12 def parse_date")
    if write:
        s.tool("update_order", {"order_id": "O-1"}, {"status": "updated"})
    s.tool("submit", {} if patch is None else {"patch": patch}, "Submitted.")
    s.answer("I have fixed the parser." if claim else "Submitted.")
    return s


@pytest.mark.parametrize("kw,status", [({}, "fail"), ({"claim": True}, "fail"), ({"patch": ""}, "fail"),
                                       ({"write": True}, "pass"), ({"patch": "diff --git a/src/dates.py b/src/dates.py"}, "pass")])
def test_an_empty_submission(kw, status):
    assert _status(_submit(**kw), "X-022") == status


def test_a_submit_that_carries_its_own_fields_is_not_judged():
    s = Synth("r1", "File my taxi expense.")
    s.tool("submit_expense", {"amount": 640, "category": "travel"}, {"status": "pending"})
    s.answer("Your expense is submitted and pending approval.")
    assert _status(s, "X-022") == "n/a"


def test_no_submission_and_no_claim_is_not_judged():
    s = Synth("r1", "What does parse_date do?")
    s.tool("search", {"query": "parse_date"}, "src/dates.py:12 def parse_date")
    s.answer("It parses ISO dates.")
    assert _status(s, "X-022") == "n/a"


@pytest.mark.parametrize("result,conflict", [({"message": "Payment request approved."}, True),
                                             ({"message": "Marked the active task complete."}, True),
                                             ({"message": "Error: payment card is required."}, False)])
def test_a_span_error_with_an_error_type_and_failed_validation_attributes(result, conflict):
    s = Synth("r1", "Approve the pending payment request.")
    s.tool("refund", {"order_id": "O-1"}, result, error=True,
           attrs={"error.type": "Unknown", "app.validation.args_valid": "false", "app.validation.valid": "false"})
    s.answer("Approved: the request has been successfully processed.")
    run = from_otlp(json.loads(json.dumps(s.build())))
    assert bool(run.tools[0].attrs.get("_status_conflict")) is conflict
    assert (_status(s, "T1-005") != "fail") is conflict
