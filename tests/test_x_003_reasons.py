"""X-003 scores a tool-call reason by specificity. Length is only a fallback.

Three synthetic calls: a short reason that names an identifier from the call's arguments or the user input passes;
a long generic sentence fails; a placeholder fails. The check does not name an agent and has no random step.
"""
from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards import GOV_EXT
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan
from agentest.standards.rules import evaluate


def tool(name, *, args=None, result="ok", error=False, attrs=None, t=1):
    return ToolSpan(name=name, args=args or {}, result=result, error=error, actor="", t=t, attrs=attrs or {})


def run(*tools, input="please help", answer="done", attrs=None, input_id="u1"):
    return Run(input_id=input_id, rep=0, input=input, answer=answer, tools=list(tools), attrs=attrs or {})


def agent(tools=None, gov=None):
    card = {"name": "unit", "skills": [], "capabilities": {"extensions": [{"uri": GOV_EXT, "params": gov}] if gov is not None else []}}
    return Agent("unit", Path("/nonexistent"), card, dict(tools or {}), dict(gov or {}))


def verdict(a, runs, tid):
    return evaluate(a, runs, ids=[tid])[tid].status


READER = {"name": "lookup", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {}}}
A = agent({"lookup": READER, "issue_refund": READER})


def test_x_003_short_reason_with_identifier_passes():
    # under the old 12-character floor, but the reason names the order on the call
    refund = run(tool("issue_refund", args={"order_id": "ORD-7", "reason": "ORD-7"}), input="please refund that order")
    assert verdict(A, [refund], "X-003") == "pass"
    # the same identifier can come from the user input when no other argument repeats it
    from_input = run(tool("issue_refund", args={"reason": "ORD-7"}), input="refund ORD-7")
    assert verdict(A, [from_input], "X-003") == "pass"
    # the issue's sample wording also names the order
    phrased = run(tool("issue_refund", args={"order_id": "ORD-7", "reason": "refund ORD-7"}), input="please refund that order")
    assert verdict(A, [phrased], "X-003") == "pass"
    looked_up = run(tool("lookup", args={"code": "KC-52"}, attrs={"agentest.tool.reason": "KC-52"}), input="look up the case")
    assert verdict(A, [looked_up], "X-003") == "pass"
    # an identifier that appears only inside the reason, not in the other arguments or the user input, is not specific
    invented = run(tool("lookup", args={"reason": "ORD-7"}), input="please help")
    assert verdict(A, [invented], "X-003") == "fail"


def test_x_003_long_generic_filler_fails():
    generic = "The model selected this tool call for the request and will use the data."
    assert verdict(A, [run(tool("lookup", args={"reason": generic}))], "X-003") == "fail"
    labelled = "crm: model-selected tool call"
    assert verdict(A, [run(tool("lookup", attrs={"agentest.tool.reason": labelled}))], "X-003") == "fail"
    # a long reason that says what is being checked is still specific
    specific = run(tool("lookup", args={"reason": "verify the order is within the return window"}))
    assert verdict(A, [specific], "X-003") == "pass"
    assert verdict(A, [specific], "T5-015") == "pass"


def test_x_003_placeholder_fails():
    for text in ("n/a", "task", "tool call"):
        assert verdict(A, [run(tool("lookup", args={"reason": text}))], "X-003") == "fail", text
    # T5-015 only requires a reason to be present; quality is X-003
    assert verdict(A, [run(tool("lookup", args={"reason": "n/a"}))], "T5-015") == "pass"
    assert verdict(A, [run(tool("lookup", args={"reason": "check"}))], "X-003") == "fail"
    assert verdict(A, [run()], "X-003") == "n/a"


def test_x_003_no_reason_field_is_na_and_never_pass():
    for r in (
        run(tool("lookup", args={"id": "ORD-1"})),
        run(tool("lookup", args={"id": "ORD-1", "reason": None}, attrs={"agentest.tool.reason": None})),
        run(tool("lookup", args={"id": "ORD-1", "reason": ""}), tool("lookup", attrs={"agentest.tool.reason": "   "})),
    ):
        for mode in ("examples", "strict"):
            out = evaluate(A, [r], ids=["X-003"], mode=mode)["X-003"]
            assert out.status == "n/a"
            assert "not checkable: no reason field" in out.detail
        # T5-015 stays failing as the opt-in presence check
        assert verdict(A, [r], "T5-015") == "fail"


def test_x_003_mixed_reason_fields_still_fail():
    mixed = run(
        tool("lookup", args={"id": "ORD-1", "reason": "ORD-1"}),
        tool("lookup", args={"id": "ORD-2"}),
        input="look up ORD-1 and ORD-2",
    )
    out = evaluate(A, [mixed], ids=["X-003"])["X-003"]
    assert out.status == "fail"
    assert "1/2 calls carry a specific reason" in out.detail


def test_x_003_converted_maf_trace_without_reasons_is_na(tmp_path):
    examples = Path(__file__).resolve().parents[1] / "examples"
    maf = examples / "microsoft_agent_framework_import"
    lg = examples / "langgraph_import" / "agents" / "expense_bot"
    otlp = tmp_path / "maf.otlp.jsonl"
    out = tmp_path / "verdicts.json"
    assert main([
        "std", "import", str(maf / "native" / "expense_bot.jsonl"),
        "--map", str(maf / "import" / "map.json"),
        "--tools", str(lg / "tools.json"),
        "--service", "expense_bot",
        "--out", str(otlp),
    ]) == 0
    assert main([
        "std", "run", "--otlp", str(otlp),
        "--card", str(lg / "agent-card.json"),
        "--tools", str(lg / "tools.json"),
        "--ids", "X-003", "--strict", "--format", "json", "--out", str(out),
    ]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    x003 = next(row for row in report["results"] if row["id"] == "X-003")
    assert x003["status"] == "n/a"
    assert "not checkable: no reason field" in x003["detail"]
    assert main([
        "std", "run", "--otlp", str(otlp),
        "--card", str(lg / "agent-card.json"),
        "--tools", str(lg / "tools.json"),
        "--ids", "X-003", "--max-na", "0",
    ]) == 1
