"""Google Genkit trace spans import to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
GK = ROOT / "examples" / "genkit_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = GK / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_genkit_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "genkit.otlp.jsonl"
    assert main(["std", "import", str(GK / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "genkit.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 129 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_genkit_span_shape():
    first = json.loads((GK / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    spans = first["trace"]
    subtypes = [s["attributes"]["genkit:metadata:subtype"] for s in spans]
    assert subtypes[0] == "flow" and {"util", "model", "tool.v2"} <= set(subtypes)
    root = spans[0]
    assert root["attributes"]["genkit:isRoot"] is True and "parentSpanId" not in root
    assert all(s["traceId"] == root["traceId"] and len(s["traceId"]) == 32 for s in spans)
    tool = next(s for s in spans if s["attributes"]["genkit:metadata:subtype"] == "tool.v2")
    attrs = tool["attributes"]
    assert attrs["genkit:type"] == "action" and attrs["genkit:state"] == "success"
    assert isinstance(json.loads(attrs["genkit:input"]), dict)
    assert set(json.loads(attrs["genkit:output"])) == {"output"}  # the multipart tool response


def _span(sid, name, sub, inp=None, out=None, state="success", start=0, **extra):
    attrs = {"genkit:type": "action", "genkit:metadata:subtype": sub, "genkit:name": name, "genkit:state": state}
    if inp is not None:
        attrs["genkit:input"] = json.dumps(inp)
    if out is not None:
        attrs["genkit:output"] = json.dumps(out)
    attrs.update(extra.pop("attrs", {}))
    return {"spanId": sid, "traceId": "t", "startTime": start, "attributes": attrs, "displayName": name, **extra}


def _ep(spans, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": spans}, json.loads(MAP.read_text()), base=GK / "import")


def test_tool_spans_in_time_order_with_errors_and_the_flow_reply():
    ep = _ep([
        _span("w", "write", "tool.v2", {"k": 1}, {"output": "ignored"}, state="error", start=3,
              status={"code": 2, "message": "boom"}),
        _span("r", "flow", "flow", "do it", "done", start=0, attrs={"genkit:isRoot": True}),
        _span("m", "googleai/gemini-2.5-flash", "model", {"messages": []}, {"message": {"role": "model"}}, start=1),
        _span("l", "lookup", "tool.v2", {"q": "x"}, {"output": {"row": 7}}, start=2),
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "l", {"row": 7}, False), ("write", {"k": 1}, "w", "boom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("assistant", "done")]


def test_scalar_input_legacy_tool_subtype_and_plain_output():
    ep = _ep([_span("a", "t1", "tool", "raw", "plain", start=1), _span("b", "t2", "tool.v2", None, {"content": []}, start=2),
              _span("c", "t3", "tool.v2", [1, 2], None, start=3)])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [
        ("t1", {"value": "raw"}, "plain"), ("t2", {}, None), ("t3", {"value": [1, 2]}, None)]


def test_no_root_and_non_span_items_give_no_reply():
    ep = _ep(["not a span", _span("u", "generate", "util", None, {"message": {}}, start=1)])
    assert ep.tool_calls == [] and [m.role for m in ep.messages] == ["user"]
