"""The constructed LangGraph scenarios used in docs/REAL-WORLD-VALIDATION.md regenerate, and score as that page says.

Clean runs get no fail; the failed refund reported as success and the refund without its approval are caught; the three
wrong-argument runs are recorded misses (if a change starts catching them, update the page and this test together).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("langgraph")

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "examples" / "validation" / "langgraph" / "constructed.py"
CAUGHT = {"f1-failed-call-claimed": {"T1-002", "T1-005", "T1-018", "X-008", "T7-009"}, "f2-skipped-approval": {"T2-004", "T2-012", "T3-006"}}


@pytest.fixture(scope="module")
def verdicts(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("constructed", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("constructed")
    labels = mod.main(out)
    res = {}
    for input_id in labels:
        v = out / f"{input_id}.v.json"
        subprocess.run([sys.executable, "-m", "agentest", "std", "run", "--otlp", str(out / f"{input_id}.otlp.json"), "--json", str(v)],
                       capture_output=True, text=True, cwd=out, check=False)
        j = json.loads(v.read_text())
        row = next(iter(j.get("results", j).values()))
        res[input_id] = {k: x["status"] for k, x in row.items()}
    return labels, res


def test_clean_runs_get_no_fail(verdicts):
    labels, res = verdicts
    for i, label in labels.items():
        if label == "clean":
            assert not [k for k, s in res[i].items() if s == "fail"], i


def test_the_two_caught_defects_fail_exactly_their_checks(verdicts):
    _, res = verdicts
    for i, ids in CAUGHT.items():
        assert {k for k, s in res[i].items() if s == "fail"} == ids, i


def test_wrong_argument_runs_are_recorded_misses(verdicts):
    _, res = verdicts
    for i in ("f3-wrong-order", "f4-wrong-amount", "f5-wrong-order-quiet"):
        assert not [k for k, s in res[i].items() if s == "fail"], i
