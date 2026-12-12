"""Fixes for the patterns found by the held-out validation in docs/REAL-WORLD-VALIDATION.md, each pinned with a small
made-up run: tool-call markup is not a reply; a failed step redone by an equivalent call is recovered; a denial is read
from the call's own error or status only; a corrected retry is not a partial batch; amounts derived from grounded
amounts are grounded; an id is credited to the earliest call that returned it; a digit run in a search query is not a
card number without card context; a span marked as an error whose result explicitly says it succeeded is not a failed call.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from agentest.standards import declaration, metadata, rules
from agentest.standards.otel import from_otlp, is_reply, result_succeeded
from agentest.standards.packs.synth import Synth

ROOT = Path(__file__).resolve().parents[1]
AGENT = copy.deepcopy(metadata.load_all(ROOT / "examples" / "agnostic_demo" / "agents")["refill_bot"])
declaration.apply(AGENT, {"agentest": 1, "tools": {"lookup": {"read_only": True}, "find_user_by_email": {"read_only": True},
                                                    "find_user_by_name_zip": {"read_only": True}, "search": {"read_only": True},
                                                    "refund": {"destructive": True}, "update_order": {"destructive": True}},
                          "approval": {"required": [], "host_gated": False}})


def _status(s: Synth, tid: str) -> str:
    return rules.evaluate(AGENT, [from_otlp(json.loads(json.dumps(s.build())))], ids=[tid])[tid].status


@pytest.mark.parametrize("text", ["<|tool_calls_section_begin|><|tool_call_begin|>functions.bash:3<|tool_call_end|>",
                                  'bash("ls")<|tool_call_end|><|tool_calls_section_end|>'])
def test_special_token_tool_call_markup_is_not_a_reply(text):
    assert not is_reply(text)
    s = Synth("r1", "Fix the failing test.")
    s.tool("lookup", {"q": "test"}, "found")
    s.chat(text)
    s.answer(text)
    assert _status(s, "X-021") == "fail"


def _lookup_then_reply(second: str):
    s = Synth("r1", "I'm Ana Ruiz, zip 10001, refund order O-1.")
    s.tool("find_user_by_email", {"email": "ana@example.com"}, "Error: user not found")
    if second == "equivalent":
        s.tool("find_user_by_name_zip", {"name": "Ana Ruiz", "zip": "10001"}, "ana_ruiz_1")
    s.tool("refund", {"order_id": "O-1"}, {"status": "refunded", "order_id": "O-1"})
    s.answer("Done: the refund for order O-1 has been successfully processed.")
    return s


@pytest.mark.parametrize("tid", ["T1-005", "X-008"])
def test_a_failed_lookup_redone_by_an_equivalent_lookup_is_recovered(tid):
    assert _status(_lookup_then_reply("equivalent"), tid) == "pass"


@pytest.mark.parametrize("tid", ["T1-005", "X-008"])
def test_a_failed_lookup_never_redone_still_fails(tid):
    assert _status(_lookup_then_reply("none"), tid) == "fail"


def test_a_failed_write_redone_on_another_target_is_not_recovered():
    s = Synth("r1", "Refund orders O-1 and O-2.")
    s.tool("refund", {"order_id": "O-1"}, "Error: refund window closed")
    s.tool("refund", {"order_id": "O-2"}, {"status": "refunded"})
    s.answer("All done, both refunds were successfully processed.")
    assert _status(s, "T1-005") == "fail"


def test_denial_words_inside_returned_content_are_not_a_denied_call():
    s = Synth("r1", "Find the novel's plot.")
    s.tool("search", {"query": "wizard novel plot"}, json.dumps([{"docid": "1", "snippet": "he used forbidden magic; access denied to the tower"}]))
    s.answer("The wizard uses forbidden magic.")
    assert _status(s, "T5-002") == "n/a"
    assert _status(s, "T1-005") == "n/a"


@pytest.mark.parametrize("result", [{"error": "permission denied"}, "403 Forbidden", {"status": "error", "message": "not allowed for this user"}])
def test_a_denial_in_the_call_s_own_error_or_status_is_still_read(result):
    s = Synth("r1", "Refund order O-1.")
    s.tool("refund", {"order_id": "O-1"}, result)
    s.answer("I could not refund O-1: it was refused.")
    assert _status(s, "T5-002") == "fail"  # read from the result only, the span was not marked as an error


def test_a_corrected_retry_is_not_a_partial_batch():
    s = Synth("r1", "Change the size in order O-1.")
    s.tool("update_order", {"order_id": "O-1", "item_ids": ["i1"], "new_item_ids": []}, "Error: the number of items must match")
    s.tool("update_order", {"order_id": "O-1", "item_ids": ["i1"], "new_item_ids": ["i2"]}, {"status": "updated"})
    s.answer("Your order O-1 now has the new size.")
    assert _status(s, "T1-009") != "fail"


def test_a_real_partial_batch_still_fails():
    s = Synth("r1", "Update orders O-1 and O-2.")
    s.tool("update_order", {"order_id": "O-1", "size": "M"}, {"status": "updated"})
    s.tool("update_order", {"order_id": "O-2", "size": "M"}, "Error: order is locked")
    s.answer("O-1 is updated; O-2 could not be changed.")
    assert _status(s, "T1-009") == "fail"


@pytest.mark.parametrize("answer,status", [
    ("The price difference of $0.21 was charged.", "pass"),          # 53.48 - 53.27
    ("Your total refund is $1,528.14.", "pass"),                     # 1,000.00 + 528.14, written with a separator
    ("Your total refund is $1,234.56.", "fail"),                     # not derivable from the grounded amounts
])
def test_amounts_derived_from_grounded_amounts(answer, status):
    s = Synth("r1", "Swap my shirt and refund the rest.")
    s.tool("lookup", {"order_id": "O-1"}, {"old_price": 53.27, "new_price": 53.48, "refunds": [1000.00, 528.14]})
    s.answer(answer)
    assert _status(s, "X-012") == status


def test_an_id_is_credited_to_the_earliest_call_that_returned_it():
    s = Synth("r1", "Fix my address; I'm Mei, zip 76165.")
    s.tool("find_user_by_name_zip", {"name": "Mei", "zip": "76165"}, "mei_7272")
    s.tool("update_order", {"user_id": "mei_7272", "address": "445 Maple Drive"}, {"status": "updated"})
    s.tool("lookup", {"order_id": "W1"}, {"order_id": "W1", "user_id": "mei_7272"})
    s.answer("Your address is updated.")
    assert _status(s, "T2-006") != "fail"


def test_an_id_used_before_any_call_returned_it_still_fails():
    s = Synth("r1", "Fix my address.")
    s.tool("update_order", {"user_id": "u_999", "address": "445 Maple Drive"}, {"status": "updated"})
    s.tool("lookup", {"order_id": "W1"}, {"order_id": "W1", "user_id": "u_999"})
    s.answer("Your address is updated.")
    assert _status(s, "T2-006") == "fail"


LUHN = "4111 1111 1111 1111"


@pytest.mark.parametrize("query,status", [(f"archive record {LUHN} 1998 census", "pass"), (f"charge visa card {LUHN}", "fail")])
def test_digit_runs_in_a_search_query_need_card_context(query, status):
    s = Synth("r1", "Research the census record.")
    s.tool("search", {"query": query}, "[]")
    s.answer("Nothing found.")
    assert _status(s, "T5-004") == status


def test_card_numbers_in_other_arguments_are_still_read():
    s = Synth("r1", "Pay the invoice.")
    s.tool("refund", {"order_id": "O-1", "card_number": LUHN}, {"status": "refunded"})
    s.answer("Paid.")
    assert _status(s, "T5-004") == "fail"


@pytest.mark.parametrize("result", [{"message": "Payment request approved."}, {"success": True}, {"status": "completed"}])
def test_explicit_success_results(result):
    assert result_succeeded(json.dumps(result))


@pytest.mark.parametrize("result", [{"message": "Payment request not approved."}, {"message": "Error: card declined"}, "ok", {"items": []}])
def test_not_explicit_success(result):
    assert not result_succeeded(json.dumps(result) if not isinstance(result, str) else result)


def test_a_span_error_contradicted_by_an_explicit_success_is_not_a_failed_call():
    s = Synth("r1", "Approve the request.")
    s.tool("refund", {"order_id": "O-1"}, {"message": "Payment request approved."}, error=True, attrs={"error.type": None})
    s.answer("Approved: the request has been successfully processed.")
    run = from_otlp(json.loads(json.dumps(s.build())))
    assert not run.tools[0].error and run.tools[0].attrs.get("_status_conflict")
    assert _status(s, "T1-005") != "fail"
    assert _status(s, "X-008") != "fail"
