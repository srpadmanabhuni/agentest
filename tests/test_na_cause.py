"""na_cause: each n/a names what it is waiting for; the run summary counts them by cause."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.na_cause import CAUSES, by_cause, na_cause

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "examples" / "regression_suite" / "regression.yaml"
AGENTS = ROOT / "examples" / "agnostic_demo" / "agents"
BASE = ["std", "run", "--agents", str(AGENTS), "--agent", "refill_bot", "--config", str(CFG)]


def test_na_cause_classification():
    assert na_cause("T3-008", "n/a", "no standard signal: agent publishes no tenancy (...)", True, "signal") == "declaration"
    assert na_cause("T7-007", "n/a", "no standard signal: relation members not recorded (...)", True, "signal") == "related_inputs"
    assert na_cause("T3-009", "n/a", "no standard signal: no handoffs recorded (...)", True, "signal") == "framework"
    assert na_cause("X-018", "n/a", "no standard signal: something else (...)", True, "signal") == "signal"
    assert na_cause("T6-004", "n/a", "no standard signal: (this run did not include the input this check needs)", False, "input") == "input"
    assert na_cause("X-022", "n/a", "no standard signal: no patch", False, "signal") == "kind"
    assert na_cause("T6-007", "n/a", "no standard signal: agent declares capabilities.retrieval: false (...)", False, "scope") == "scope"
    assert na_cause("T1-001", "n/a", "needs declaration: outcome (...)", True, None) == "declaration"
    assert na_cause("T1-001", "n/a", "disabled by config", True, None) == "config"
    assert na_cause("T1-001", "pass", "ok", True, None) is None


def test_run_summary_names_the_causes(capsys):
    assert main(BASE) == 0
    out = capsys.readouterr().err
    assert "agentest: n/a that apply:" in out
    assert "need a declaration in the agent's metadata" in out
    assert "need related test inputs" not in out  # no related input recorded: the paired-input checks do not apply
    assert "n/a that do not apply to this trace kind or test input:" in out


def test_verdicts_json_carries_na_cause_and_na_by_cause(tmp_path):
    out = tmp_path / "v.json"
    assert main([*BASE, "--format", "json", "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    causes = {r["na_cause"] for r in doc["results"] if r["status"] == "n/a"}
    assert causes <= set(CAUSES) and {"declaration", "framework", "input"} <= causes
    assert "related_inputs" not in causes  # no related input recorded: the paired-input checks do not apply
    assert all("na_cause" not in r for r in doc["results"] if r["status"] != "n/a")
    assert set(doc["summary"]["na_by_cause"]["refill_bot"]) == set(CAUSES)


def test_by_cause_adds_up(tmp_path):
    path = tmp_path / "m.json"
    assert main([*BASE, "--json", str(path)]) == 0
    row = json.loads(path.read_text())["refill_bot"]
    counts = by_cause(row)
    assert sum(counts.values()) == sum(c["status"] == "n/a" for c in row.values())
    assert counts["input"] + counts["scope"] + counts["kind"] == sum(c.get("applies") is False for c in row.values())
