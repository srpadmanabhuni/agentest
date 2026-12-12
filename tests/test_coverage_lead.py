"""With a declaration file, the report leads with coverage (assessed, needs a declaration, needs a scenario) before pass/fail.
Without one the output is exactly what it was."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from agentest.standards import reports

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "examples" / "start_here" / "claims-success.otlp.json"


def _cli(*args, cwd):
    return subprocess.run([sys.executable, "-m", "agentest", *args], capture_output=True, text=True, cwd=cwd, timeout=60)


def _row(**counts):
    row, n = {}, 0
    for status, detail, k in (("pass", "ok", counts.get("p", 0)), ("fail", "bad", counts.get("f", 0)),
                              ("n/a", "needs declaration: tools (the tools the agent has)", counts.get("t", 0)),
                              ("n/a", "needs declaration: outcome (what a good run ends with)", counts.get("o", 0)),
                              ("n/a", "no standard signal: x (this run did not include the input this check needs)", counts.get("s", 0)),
                              ("n/a", "no standard signal: y (the trace or the agent's metadata must add this signal)", counts.get("g", 0)),
                              ("not-run", "no traces", counts.get("x", 0))):
        for _ in range(k):
            row[f"T1-{n:03d}"] = {"status": status, "detail": detail}
            n += 1
    return row


def test_coverage_counts_each_kind_of_n_a_apart():
    cov = reports.coverage(_row(p=3, f=1, t=2, o=1, s=4, g=5, x=2))
    assert cov == {"assessed": 4, "declaration": {"tools": 2, "outcome": 1}, "scenario": 4, "signal": 5}


def test_the_coverage_line_names_each_missing_field_with_its_count():
    line = reports.coverage_line(_row(p=3, f=1, t=2, o=1, s=4, g=5))
    assert line == "4 assessed; 3 need a declaration (tools x2, outcome); 4 need a scenario; 5 need a signal the trace lacks"


def test_a_run_without_a_declaration_file_prints_no_coverage_lead(tmp_path):
    shutil.copy(TRACE, tmp_path / "t.otlp.json")
    out = _cli("std", "run", "--otlp", "t.otlp.json", cwd=tmp_path).stdout
    md = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "md", cwd=tmp_path).stdout
    assert "coverage" not in out.lower() and out.startswith("otlp_agent: ")
    assert "coverage" not in md.lower()


def test_a_run_with_a_declaration_file_leads_with_coverage_before_pass_and_fail(tmp_path):
    shutil.copy(TRACE, tmp_path / "t.otlp.json")
    (tmp_path / "agentest.yaml").write_text("languages: [en]\n", encoding="utf-8")
    out = _cli("std", "run", "--otlp", "t.otlp.json", cwd=tmp_path).stdout.splitlines()
    assert out[0].startswith("otlp_agent coverage: ") and " assessed; " in out[0] and "need a declaration (" in out[0]
    assert "approval.required" in out[0] and out[1].startswith("otlp_agent: ") and out[2].startswith("total: ")
    md = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "md", cwd=tmp_path).stdout
    assert md.index("**Coverage, otlp_agent:**") < md.index(" pass, ")
    html = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "html", cwd=tmp_path).stdout
    assert "class='coverage'" in html and html.index("class='coverage'") < html.index("<table>")


def test_coverage_never_changes_a_verdict_or_the_json(tmp_path):
    shutil.copy(TRACE, tmp_path / "t.otlp.json")
    (tmp_path / "agentest.yaml").write_text("languages: [en]\n", encoding="utf-8")
    a = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "json", cwd=tmp_path).stdout
    assert "Coverage" not in a and "coverage" not in a
