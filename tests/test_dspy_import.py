"""DSPy ReAct trajectories import to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
DS = ROOT / "examples" / "dspy_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = DS / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_dspy_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "dspy.otlp.jsonl"
    assert main(["std", "import", str(DS / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "dspy.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_dspy_trajectory_shape():
    first = json.loads((DS / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    (trajectory,) = first["trace"]
    assert list(trajectory) == [f"{k}_{n}" for n in range(3) for k in ("thought", "tool_name", "tool_args", "observation")]
    assert [trajectory[f"tool_name_{n}"] for n in range(3)] == ["get_policy", "submit_expense", "finish"]
    assert isinstance(trajectory["tool_args_1"], dict) and trajectory["observation_2"] == "Completed."


def _ep(trajectory, reply=None, inp="do it"):
    raw = {"agent": "a", "input": inp, "trace": [trajectory]}
    if reply is not None:
        raw["output"] = {"final_answer": reply}
    return adapt(raw, json.loads(MAP.read_text()), base=DS / "import")


def test_tool_calls_results_and_reply_skip_finish_and_thoughts():
    ep = _ep({"thought_0": "look up", "tool_name_0": "lookup", "tool_args_0": {"q": "x"}, "observation_0": "row 7",
              "thought_1": "write it", "tool_name_1": "write", "tool_args_1": {"k": 1}, "observation_1": None,
              "thought_2": "done", "tool_name_2": "finish", "tool_args_2": {}, "observation_2": "Completed."}, reply="done")
    assert [(c.name, c.arguments, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "row 7", False), ("write", {"k": 1}, None, False)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("assistant", "done")]  # thoughts are not replies


def test_steps_run_in_numeric_order_and_scalar_arguments_are_kept():
    traj = {f"tool_name_{n}": f"t{n}" for n in (10, 2, 0)}
    traj.update({"tool_args_2": "raw text", "tool_args_0": None})
    assert [(c.name, c.arguments) for c in _ep(traj).tool_calls] == [("t0", {}), ("t2", {"value": "raw text"}), ("t10", {})]


def test_no_trajectory_and_blank_reply_give_no_calls_and_no_reply():
    ep = _ep({"thought_0": "nothing applies", "tool_name_0": "finish", "tool_args_0": {}, "observation_0": "Completed."}, reply="  ")
    assert ep.tool_calls == [] and [m.role for m in ep.messages] == ["user"]
    assert adapt({"agent": "a", "input": "x", "trace": ["not a dict"]}, json.loads(MAP.read_text()), base=DS / "import").tool_calls == []
