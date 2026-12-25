"""`agentest scan [PATH]`: folder search, the no-path default, and `--badge-json` (shields.io endpoint JSON)."""
import json
import shutil
from pathlib import Path

from agentest.cli import main
from agentest.standards import scan

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "examples" / "first_trace" / "trace.otlp.json"
TOOLS = ROOT / "examples" / "first_trace" / "tools.json"
REPO = "https://github.com/srpadmanabhuni/agentest"


def _project(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    (proj / "traces").mkdir(parents=True)
    shutil.copy(TRACE, proj / "traces" / "run.otlp.json")
    shutil.copy(TOOLS, proj / "tools.json")  # not a trace: no resourceSpans
    (proj / "config.json").write_text('{"name": "demo"}\n')
    hidden = proj / ".venv" / "lib"
    hidden.mkdir(parents=True)
    shutil.copy(TRACE, hidden / "cached.otlp.json")  # inside a skipped folder
    return proj


def test_no_path_searches_the_current_folder(tmp_path, capsys, monkeypatch):
    proj = _project(tmp_path)
    monkeypatch.chdir(proj)
    assert main(["scan"]) == 0
    out = capsys.readouterr().out
    assert "scanned 1 trace file(s) found in ." in out
    assert "total:" in out
    assert (proj / "agentest-badge.svg").is_file()
    assert f"[![tested with agentest]({scan.STATIC_BADGE_URL})]({REPO})" in out


def test_a_folder_path_finds_traces_and_matches_naming_them(tmp_path, capsys):
    proj = _project(tmp_path)
    a, b = tmp_path / "a.svg", tmp_path / "b.svg"
    assert main(["scan", str(proj), "--badge-out", str(a)]) == 0
    assert "scanned 1 trace file(s)" in capsys.readouterr().out
    assert main(["scan", str(proj / "traces" / "run.otlp.json"), "--badge-out", str(b)]) == 0
    capsys.readouterr()
    assert a.read_bytes() == b.read_bytes()


def test_found_traces_are_the_otlp_ones(tmp_path):
    proj = _project(tmp_path)
    assert [p.name for p in scan.find_traces(proj)] == ["run.otlp.json"]


def test_json_lines_traces_are_found(tmp_path):
    line = json.dumps({"resourceSpans": []})
    (tmp_path / "a.jsonl").write_text(line + "\n")
    (tmp_path / "b.jsonl").write_text('{"other": 1}\n')
    assert [p.name for p in scan.find_traces(tmp_path)] == ["a.jsonl"]


def test_a_folder_with_no_traces_exits_2_and_writes_no_badge(tmp_path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "tools.json").write_text("{}")
    badge = tmp_path / "b.svg"
    assert main(["scan", str(empty), "--badge-out", str(badge)]) == 2
    assert "no trace files found" in capsys.readouterr().err
    assert not badge.exists()


def test_badge_json_is_the_shields_endpoint_of_std_run(tmp_path, capsys):
    sj, tj = tmp_path / "scan.json", tmp_path / "std.json"
    assert main(["scan", str(TRACE), "--tools", str(TOOLS), "--badge-out", str(tmp_path / "b.svg"),
                 "--badge-json", str(sj)]) == 0
    assert f"shields.io endpoint JSON written to {sj}" in capsys.readouterr().out
    main(["std", "run", "--otlp", str(TRACE), "--tools", str(TOOLS), "--shields-out", str(tj)])
    capsys.readouterr()
    assert sj.read_bytes() == tj.read_bytes()
    doc = json.loads(sj.read_text())
    assert doc["schemaVersion"] == 1 and doc["label"] == "agentest"
    assert doc["message"].endswith("fail") or doc["message"] == "no run"


def test_no_badge_json_unless_asked(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["scan", str(TRACE)])
    capsys.readouterr()
    assert not list(tmp_path.glob("*.json"))


def test_a_missing_badge_json_folder_exits_2(tmp_path, capsys):
    assert main(["scan", str(TRACE), "--badge-out", str(tmp_path / "b.svg"),
                 "--badge-json", str(tmp_path / "no" / "x.json")]) == 2
    assert "--badge-json" in capsys.readouterr().err
    assert not (tmp_path / "b.svg").exists()


def test_named_trace_files_behave_as_before(tmp_path, capsys):
    assert main(["scan", str(tmp_path / "nope.json"), "--badge-out", str(tmp_path / "b.svg")]) == 2
    assert "is not a file" in capsys.readouterr().out


def test_readme_and_badge_doc_carry_the_static_badge():
    snippet = scan.static_snippet()
    assert snippet in (ROOT / "README.md").read_text(encoding="utf-8")
    assert snippet in (ROOT / "docs" / "badge.md").read_text(encoding="utf-8")
