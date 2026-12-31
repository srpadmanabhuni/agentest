"""Exercise the offline adapter without a control plane or framework import."""

import json
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards.importers import NativeLogError, adapt

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
BOT = EXAMPLES / "langgraph_import" / "agents" / "expense_bot"
HX = EXAMPLES / "hexagon_import"
MAP = HX / "import" / "map.json"


def test_expense_verdicts_match_langgraph(tmp_path):
    trace = tmp_path / "expense.otlp.jsonl"
    tools = str(BOT / "tools.json")
    assert main(["std", "import", str(HX / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", tools, "--service", "expense_bot", "--out", str(trace)]) == 0

    def verdicts(path):
        report = tmp_path / "report.json"
        assert main(["std", "run", "--otlp", str(path), "--tools", tools, "--card", str(BOT / "agent-card.json"),
                     "--format", "json", "--out", str(report)]) in (0, 1)
        return {row["id"]: row["status"] for row in json.loads(report.read_text())["results"]}

    got = verdicts(trace)
    assert got == verdicts(BOT / "traces" / "expense_bot.otlp.jsonl")
    assert "fail" in got.values()


def episode(events):
    return adapt({"agent": "a", "input": "check two claims", "trace": events},
                 json.loads(MAP.read_text()), base=MAP.parent)


def test_same_tool_returns_in_reverse_order():
    calls = [{"type": "expense.call", "data": {"call_id": key, "name": "lookup", "args": {"id": key}}}
             for key in ("a", "b")]
    results = [
        {"type": "expense.result", "data": {"call_id": "b", "result": "missing", "error": True}},
        {"type": "expense.result", "data": {"call_id": "a", "result": "pending"}},
    ]
    ep = episode(calls + results)
    assert [(c.arguments["id"], c.result, c.error) for c in ep.tool_calls] == [
        ("a", "pending", False), ("b", "missing", True)]
    assert episode(calls).tool_calls[0].result is None
    with pytest.raises(NativeLogError):
        episode(calls + calls)
    with pytest.raises(NativeLogError):
        episode(calls + results + results)


@pytest.mark.parametrize("kind", ["expense.call", "expense.result"])
@pytest.mark.parametrize("fields", [{}, {"call_id": ["a"]}, {"call_id": {"id": "a"}}],
                         ids=["missing", "array", "object"])
def test_invalid_call_id_is_an_import_error(kind, fields, tmp_path, capsys):
    row = json.loads((HX / "native" / "expense_bot.jsonl").read_text().splitlines()[0])
    data = next(event["data"] for event in row["trace"] if event["type"] == kind)
    del data["call_id"]
    data.update(fields)
    source = tmp_path / "bad.jsonl"
    source.write_text(json.dumps(row) + "\n")

    assert main(["std", "import", str(source), "--map", str(MAP),
                 "--out", str(tmp_path / "bad.otlp.jsonl")]) == 2
    out, err = capsys.readouterr()
    assert "call_id" in out + err
    assert "Traceback" not in out + err
