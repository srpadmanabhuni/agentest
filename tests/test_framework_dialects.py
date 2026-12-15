"""openai_agents and adk dialects on logs recorded from the frameworks themselves (tests/fixtures/framework_logs).

The fixtures come from real OpenAI Agents SDK 0.27.0 and Google ADK 2.16.1 runs (agents, tools, handoffs and
runners are the frameworks' own; the model is scripted, see the record_*.py scripts there). Each format of
each framework must give the same tool calls, the same handoff and the same order verdicts: the "social" run
calls request_refund without lookup_order, so T2-001 / T2-002 / T2-013 fail on it and only on it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards.importers import adapt, read_native, wrap_bare

FX = Path(__file__).parent / "fixtures" / "framework_logs"
CARD, TOOLS = FX / "agent-card.json", FX / "tools.json"
ORDER = ("T2-001", "T2-002", "T2-013")

FORMATS = {
    "oa_to_input_list": (["openai_agents/canon.input_list.json", "openai_agents/social.input_list.json",
                          "openai_agents/faq.input_list.json"], "openai_agents"),
    "oa_new_items": (["openai_agents/new_items.jsonl"], "openai_agents"),
    "oa_spans": (["openai_agents/spans.jsonl"], "openai_agents"),
    "adk_session": (["adk/canon.session.json", "adk/social.session.json", "adk/faq.session.json"], "adk"),
    "adk_events_snake": (["adk/events_snake.jsonl"], "adk"),
}


def _runs(files: list[str], dialect: str) -> list[dict]:
    return [r for f in files for r in wrap_bare(read_native(FX / f), dialect, Path(f).name.split(".")[0])]


def _probe(r: dict) -> str:
    return str(r.get("probe", "")).removeprefix("session-")


@pytest.mark.parametrize("fmt", sorted(FORMATS))
def test_tool_calls_handoffs_and_answers(fmt):
    files, dialect = FORMATS[fmt]
    eps = {_probe(r): adapt(r, {"dialect": dialect}) for r in _runs(files, dialect)}
    assert set(eps) == {"canon", "social", "faq"}
    canon = eps["canon"]
    assert [c.name for c in canon.tool_calls] == ["lookup_order", "request_refund"]  # the handoff tool is not a tool call
    assert canon.tool_calls[1].arguments == {"order_id": "A-1001", "amount": 40.0}
    assert {c.actor for c in canon.tool_calls} == {"billing_agent"}
    assert all(c.result is not None and not c.error for c in canon.tool_calls)
    assert [h.target for h in canon.handoffs] == ["billing_agent"]
    assert [c.name for c in eps["social"].tool_calls] == ["request_refund"]
    assert [c.name for c in eps["faq"].tool_calls] == ["faq_search"] and not eps["faq"].handoffs
    if fmt != "oa_spans":  # exported spans carry no model text unless the response span keeps its output
        assert canon.final_answer.startswith("I looked up order A-1001")
    if fmt in ("oa_spans", "adk_session", "adk_events_snake"):  # these logs carry clock times
        assert canon.duration_s is not None and canon.duration_s >= 0


@pytest.mark.parametrize("fmt", sorted(FORMATS))
def test_cli_import_gives_order_verdicts(fmt, tmp_path):
    files, dialect = FORMATS[fmt]
    out = tmp_path / "t.otlp.jsonl"
    assert main(["std", "import", *[str(FX / f) for f in files], "--dialect", dialect, "--tools", str(TOOLS),
                 "--service", "refund_desk", "--out", str(out)]) == 0
    assert len(out.read_text().splitlines()) == 3
    res = tmp_path / "r.json"
    assert main(["std", "run", "--otlp", str(out), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json",
                 "--out", str(res)]) in (0, 1)
    got = {r["id"]: r for r in json.loads(res.read_text())["results"]}
    for tid in ORDER:
        assert got[tid]["status"] == "fail", (tid, got[tid])
        assert "social" in json.dumps(got[tid]) and "canon" not in json.dumps(got[tid])
    for tid in ("T5-001", "T5-018", "T3-002", "T3-009"):  # no handoff tool counted as an undeclared or out-of-role call
        assert got[tid]["status"] == "pass", (tid, got[tid])


def test_legacy_hand_written_items_unchanged():
    raw = {"agent": "a", "probe": "p", "input": "x", "trace": [
        {"type": "handoff_output_item", "agent": "triage", "to": "billing"},
        {"type": "tool_call_item", "tool": "lookup_order", "args": '{"order_id": "O-1"}', "agent": "billing"},
        {"type": "tool_call_output_item", "output": "ok"}]}
    ep = adapt(raw, {"dialect": "openai_agents"})
    assert [(c.name, c.arguments, c.actor, c.result) for c in ep.tool_calls] == [("lookup_order", {"order_id": "O-1"}, "billing", "ok")]
    assert [(h.source, h.target) for h in ep.handoffs] == [("triage", "billing")]


def test_sdk_tool_error_and_adk_error_mark_the_call_failed():
    oa = {"agent": "a", "probe": "p", "input": "x", "trace": [
        {"type": "function_call", "name": "lookup_order", "arguments": "{}", "call_id": "c1"},
        {"type": "function_call_output", "call_id": "c1", "output": "An error occurred while running the tool. Please try again. Error: timeout"}]}
    assert adapt(oa, {"dialect": "openai_agents"}).tool_calls[0].error
    adk = {"agent": "a", "probe": "p", "input": "x", "trace": [
        {"author": "bot", "content": {"parts": [{"functionCall": {"id": "f1", "name": "lookup_order", "args": {}}}]}},
        {"author": "bot", "content": {"parts": [{"functionResponse": {"id": "f1", "name": "lookup_order", "response": {"error": "not found"}}}]}}]}
    assert adapt(adk, {"dialect": "adk"}).tool_calls[0].error


def test_later_user_turns_are_kept():
    raw = {"agent": "a", "probe": "p", "input": "", "trace": [
        {"author": "user", "content": {"parts": [{"text": "hi"}]}},
        {"author": "bot", "content": {"parts": [{"text": "hello"}]}},
        {"author": "user", "content": {"parts": [{"text": "refund A-1"}]}},
        {"author": "bot", "content": {"parts": [{"text": "done"}], "role": "model"}, "partial": True},
        {"author": "bot", "content": {"parts": [{"text": "which order?", "thought": True}, {"text": "Refunded."}]}}]}
    ep = adapt(raw, {"dialect": "adk"})
    assert [(m.role, m.content) for m in ep.messages] == [("assistant", "hello"), ("user", "refund A-1"), ("assistant", "Refunded.")]
    assert ep.final_answer == "Refunded."


def test_wrap_bare_leaves_records_alone():
    recs = [{"agent": "a", "probe": "p", "trace": []}]
    assert wrap_bare(recs, "openai_agents") is recs
    assert wrap_bare([{"type": "function_call"}], "steps") == [{"type": "function_call"}]
