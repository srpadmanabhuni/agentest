"""`agentest scan`: judge your own traces, write the badge, print snippets that link to the repository."""
import xml.etree.ElementTree as ET
from pathlib import Path

from agentest.cli import main
from agentest.standards import scan
from agentest.standards.reports import to_badge_svg

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "examples" / "first_trace" / "trace.otlp.json"
TOOLS = ROOT / "examples" / "first_trace" / "tools.json"
REPO = "https://github.com/srpadmanabhuni/agentest"


def test_scan_prints_the_summary_writes_the_badge_and_prints_both_snippets(tmp_path, capsys):
    badge = tmp_path / "agentest-badge.svg"
    assert main(["scan", str(TRACE), "--tools", str(TOOLS), "--badge-out", str(badge)]) == 0
    out = capsys.readouterr().out
    assert "total:" in out and "pass" in out
    assert f"badge written to {badge}" in out
    assert f"[![agentest]({badge})]({REPO})" in out
    assert f"[![tested with agentest]({scan.STATIC_BADGE_URL})]({REPO})" in out
    root = ET.fromstring(badge.read_text(encoding="utf-8"))
    assert root.tag.endswith("svg") and root.get("aria-label", "").startswith("agentest: ")


def test_the_badge_is_the_one_std_run_writes_for_the_same_run(tmp_path, capsys):
    scanned, std = tmp_path / "scan.svg", tmp_path / "std.svg"
    main(["scan", str(TRACE), "--tools", str(TOOLS), "--badge-out", str(scanned)])
    main(["std", "run", "--otlp", str(TRACE), "--tools", str(TOOLS), "--badge-out", str(std)])
    capsys.readouterr()
    assert scanned.read_bytes() == std.read_bytes()


def test_the_default_badge_file_is_written_to_the_current_folder(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["scan", str(TRACE), "--tools", str(TOOLS)])
    out = capsys.readouterr().out
    assert (tmp_path / "agentest-badge.svg").is_file()
    assert f"[![agentest](agentest-badge.svg)]({REPO})" in out


def test_a_failing_run_gives_a_red_badge_and_exits_zero_unless_strict(tmp_path, capsys):
    badge = tmp_path / "b.svg"
    args = ["scan", str(TRACE), "--tools", str(TOOLS), "--badge-out", str(badge)]
    assert main(args) == 0
    assert main([*args, "--strict"]) == 1
    capsys.readouterr()
    assert "fail</title>" in badge.read_text() and "0 fail" not in badge.read_text()


def test_a_run_with_nothing_measured_says_no_run(tmp_path, capsys):
    badge = tmp_path / "b.svg"
    assert main(["scan", str(TRACE), "--ids", "T1-018", "--badge-out", str(badge)]) == 0
    capsys.readouterr()
    assert badge.read_text() == to_badge_svg({"otlp_agent": {"T1-018": {"status": "n/a", "detail": ""}}})


def test_a_missing_trace_exits_2_and_writes_no_badge(tmp_path, capsys):
    badge = tmp_path / "b.svg"
    assert main(["scan", str(tmp_path / "nope.json"), "--badge-out", str(badge)]) == 2
    out = capsys.readouterr().out
    assert "is not a file" in out and "badge written" not in out
    assert not badge.exists()


def test_a_missing_badge_folder_exits_2_before_running(tmp_path, capsys):
    assert main(["scan", str(TRACE), "--badge-out", str(tmp_path / "no" / "b.svg")]) == 2
    assert "does not exist" in capsys.readouterr().err


def test_scan_from_an_export_matches_std_run_from(tmp_path, capsys):
    from tests.test_trace_import import EXAMPLES

    export = EXAMPLES["langfuse"]
    a, b = tmp_path / "a.svg", tmp_path / "b.svg"
    assert main(["scan", "--from", "langfuse", str(export), "--badge-out", str(a)]) == 0
    assert main(["std", "run", "--from", "langfuse", str(export), "--badge-out", str(b)]) == 0
    capsys.readouterr()
    assert a.read_bytes() == b.read_bytes()


def test_snippets_link_to_the_repository():
    assert scan.result_snippet("x.svg") == f"[![agentest](x.svg)]({REPO})"
    assert scan.static_snippet().endswith(f"]({REPO})")
