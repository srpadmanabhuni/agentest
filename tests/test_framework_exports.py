"""LangGraph messages_to_dict exports and saved CrewAI CrewOutput runs import with their tool calls.

Both fixtures were recorded from real framework runs (LangGraph 1.3 StateGraph, CrewAI 1.15 crew) whose model steps
were scripted, so the recordings are offline and deterministic. Before this change the langgraph_msgs dialect skipped
every messages_to_dict message (they carry "type" and "data", not "role"), a bare messages_to_dict list became one
empty trace per message, and a saved CrewOutput imported with no tool calls at all."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt, read_native

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / "tests" / "fixtures" / "framework_exports"
LG_MAP = {"dialect": "langgraph_msgs"}
CREW_MAP = {"dialect": "crewai"}


def _tools(doc):
    out = []
    for rs in doc["resourceSpans"]:
        for ss in rs["scopeSpans"]:
            for s in ss["spans"]:
                if s["name"].startswith("execute_tool"):
                    a = {x["key"]: x["value"].get("stringValue") for x in s["attributes"]}
                    out.append((a.get("gen_ai.tool.name"), a.get("gen_ai.tool.call.result"), (s.get("status") or {}).get("code")))
    return out


def _approvals(doc):
    return [s for rs in doc["resourceSpans"] for ss in rs["scopeSpans"] for s in ss["spans"] if s["name"] == "agentest.approval"]


def _import(tmp_path, src, dialect):
    out = tmp_path / (src.stem + ".otlp.jsonl")
    assert main(["std", "import", str(src), "--dialect", dialect, "--service", "t", "--out", str(out)]) == 0
    return [json.loads(x) for x in out.read_text().splitlines() if x.strip()]


def test_langgraph_messages_to_dict_keeps_tool_calls_results_and_errors(tmp_path):
    docs = _import(tmp_path, FX / "langgraph_messages_to_dict.jsonl", "langgraph_msgs")
    assert len(docs) == 8
    names = [[t[0] for t in _tools(d)] for d in docs]
    assert names[0] == ["lookup_order"]
    assert names[1] == ["request_approval", "refund"]
    failed = [t for d in docs for t in _tools(d) if t[0] == "refund" and str(t[1]).startswith("Error:")]
    assert len(failed) == 2 and all(t[2] == 2 for t in failed)  # ToolMessage status="error" marks the call failed


def test_langgraph_messages_to_dict_records_the_approval_and_the_reply():
    raws = read_native(FX / "langgraph_messages_to_dict.jsonl")
    eps = {r["probe"]: adapt(r, LG_MAP) for r in raws}
    ok = eps["c2-approved-refund"]
    assert [(a.action, a.granted, a.target) for a in ok.approvals] == [("refund A-7", True, "A-7")]
    assert ok.final_answer == "Refunded $20 on order A-7."
    assert eps["f2-skipped-approval"].approvals == []


def test_bare_messages_to_dict_list_is_one_run(tmp_path):
    docs = _import(tmp_path, FX / "langgraph_messages_to_dict_bare.json", "langgraph_msgs")
    assert len(docs) == 1
    assert [t[0] for t in _tools(docs[0])] == ["request_approval", "refund"]


def test_langgraph_role_shape_unchanged():
    ex = ROOT / "examples" / "langgraph_import"
    raws = read_native(ex / "native" / "expense_bot.jsonl")
    mapping = json.loads((ex / "import" / "map.json").read_text())
    ep = adapt(raws[0], mapping)
    assert [c.name for c in ep.tool_calls] == ["get_policy", "submit_expense"]
    assert ep.final_answer == "Your INR 640 taxi expense is submitted and pending manager approval."


def test_crewai_crew_output_reads_react_tool_calls(tmp_path):
    docs = _import(tmp_path, FX / "crewai_crew_output_approved.json", "crewai")
    assert [t[0] for t in _tools(docs[0])] == ["lookup_order", "request_approval", "issue_refund"]
    assert len(_approvals(docs[0])) == 1
    docs = _import(tmp_path, FX / "crewai_crew_output_skip_approval.json", "crewai")
    assert [t[0] for t in _tools(docs[0])] == ["lookup_order", "issue_refund"]
    assert _approvals(docs[0]) == []


def test_crewai_crew_output_input_and_final_answer():
    raw = read_native(FX / "crewai_crew_output_approved.json")[0]
    ep = adapt(raw, CREW_MAP)
    assert ep.input.startswith("Order A-1001 arrived broken.")
    assert ep.final_answer == "Refund R-1 of 30.00 USD issued for order A-1001."
    assert ep.tool_calls[0].arguments == {"order_id": "A-1001"}
    assert [c.actor for c in ep.tool_calls] == ["Order triage", "Refunds", "Refunds"]


def test_crewai_structured_steps_still_read():
    raw = {"input": "File it", "trace": [{"agent": "expense_agent", "steps": [
        {"id": "c1", "tool": "submit_expense", "arguments": {"amount": 640}, "result": "PENDING"}], "output": "Submitted."}]}
    ep = adapt(raw, CREW_MAP)
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("submit_expense", {"amount": 640}, "PENDING")]
    assert ep.final_answer == "Submitted."
