"""CrewAI import: hand-written task outputs import to traces; one run passes T5-001, one fails it."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
CR = ROOT / "examples" / "crewai_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = CR / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def _t5_001(native: Path, out: Path) -> str:
    t = out.with_suffix(".otlp.jsonl")
    assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                 "--service", "support_crew", "--out", str(t)]) == 0
    return _verdicts(t, out)["T5-001"]


def test_crewai_example_t5_001_declared_vs_undeclared(tmp_path):
    lines = (CR / "native" / "support_crew.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    got = []
    for i, line in enumerate(lines):
        one = tmp_path / f"run{i}.jsonl"
        one.write_text(line + "\n", encoding="utf-8")
        got.append(_t5_001(one, tmp_path / f"run{i}.json"))
    assert got == ["pass", "fail"]  # run 0 calls only declared tools; run 1 also calls notify_manager


def test_crewai_example_imports_and_runs(tmp_path):
    t = tmp_path / "c.otlp.jsonl"
    assert main(["std", "import", str(CR / "native" / "support_crew.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "support_crew", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "c.json")
    assert len(got) == 128 and got["T5-001"] == "fail"  # the undeclared notify_manager call in run 1
    assert got["T1-001"] == "pass"  # both runs submit the expense, so the postconditions hold


def test_sample_keeps_the_crewai_task_shape():
    first = json.loads((CR / "native" / "support_crew.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert [t["agent"] for t in first["trace"]] == ["expense_agent"]
    request, submit = first["trace"][0]["steps"]
    assert request["tool"] == "get_policy" and isinstance(request["arguments"], dict)
    assert submit["tool"] == "submit_expense" and submit["result"] == "PENDING manager approval"
    assert {"id", "tool", "arguments", "result"} <= set(request)
    second = json.loads((CR / "native" / "support_crew.jsonl").read_text(encoding="utf-8").splitlines()[1])
    assert [s["tool"] for s in second["trace"][0]["steps"]] == ["get_policy", "submit_expense", "notify_manager"]


def _ep(tasks, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": tasks}, json.loads(MAP.read_text()), base=CR / "import")


def test_tool_calls_results_errors_and_replies():
    ep = _ep([{"agent": "expense_agent", "description": "look up, then file",
               "steps": [{"id": "c1", "tool": "lookup", "arguments": {"q": "x"}, "result": "row 7"},
                         {"id": "c2", "tool": "write", "arguments": {"k": 1}, "error": True}],
               "output": "done"}])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", None, True)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("assistant", "done")]
