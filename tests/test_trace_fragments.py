"""One run whose spans arrive under two trace ids is reported as trace fragments; verdicts do not change."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards import metadata, trace_shape
from agentest.standards.otel import read_otlp_file

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / "tests" / "fixtures" / "trace_fragments"
SPLIT, ONE = FX / "split_run.otlp.json", FX / "one_trace.otlp.json"


def test_split_run_is_one_group_of_two_traces():
    groups = trace_shape.fragments(read_otlp_file(SPLIT))
    assert len(groups) == 1
    g = groups[0]
    assert g["trace_ids"] == ["a1" * 16, "b2" * 16]
    assert g["cases"] == ["refund-42#0", "refund-42#0"]
    assert any("agentest.input.id 'refund-42'" in r for r in g["reasons"])


def test_one_trace_has_no_warning():
    assert trace_shape.fragments(read_otlp_file(ONE)) == []


def test_run_warns_on_stderr_and_in_the_verdicts_document(tmp_path, capsys):
    out = tmp_path / "v.json"
    assert main(["std", "run", "--otlp", str(SPLIT), "--format", "json", "--out", str(out)]) == 0
    err = capsys.readouterr().err
    assert "otlp_agent: warning: trace fragments (a1a1a1a1, b2b2b2b2)" in err
    doc = json.loads(out.read_text())
    (w,) = doc["warnings"]
    assert w["kind"] == "trace_fragments" and w["agent"] == "otlp_agent"
    assert w["trace_ids"] == ["a1" * 16, "b2" * 16]
    assert "judged as 2 partial cases" in w["detail"]


def test_no_warnings_member_without_fragments(tmp_path):
    out = tmp_path / "v.json"
    assert main(["std", "run", "--otlp", str(ONE), "--format", "json", "--out", str(out)]) == 0
    assert "warnings" not in json.loads(out.read_text())


def test_markdown_report_carries_the_warning(tmp_path):
    out = tmp_path / "r.md"
    assert main(["std", "run", "--otlp", str(SPLIT), "--format", "md", "--out", str(out)]) == 0
    assert "**Warning, otlp_agent:**" in out.read_text()


def test_verdicts_are_the_same_with_and_without_the_detection(tmp_path, monkeypatch):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert main(["std", "run", "--otlp", str(SPLIT), "--format", "json", "--out", str(a)]) == 0
    monkeypatch.setattr(trace_shape, "warnings_for", lambda ags: [])
    assert main(["std", "run", "--otlp", str(SPLIT), "--format", "json", "--out", str(b)]) == 0
    assert json.loads(a.read_text())["results"] == json.loads(b.read_text())["results"]


def test_bundled_agents_are_not_reported():
    for d in (ROOT / "agents", ROOT / "examples" / "agnostic_demo" / "agents"):
        assert trace_shape.warnings_for(metadata.load_all(d)) == [], d
