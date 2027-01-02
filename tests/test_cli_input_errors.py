"""CLI input errors exit 2 with a message: agent directories, report files, BOM, and std import flag order."""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import patch

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
AGENT = ROOT / "agents" / "a22"
TRACE = ROOT / "examples" / "first_trace" / "trace.otlp.json"
LOG = ROOT / "tests" / "fixtures" / "framework_exports" / "langgraph_messages_to_dict.jsonl"


def _copy_agent(tmp_path: Path, name: str = "a22") -> Path:
    dest = tmp_path / name
    shutil.copytree(AGENT, dest)
    return dest


def _assert_clean_error(code: int, capsys, *needles: str) -> None:
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert code == 2
    assert "Traceback" not in text
    for needle in needles:
        assert needle in text
    return captured


def test_agent_dir_invalid_card_exits_2(tmp_path, capsys):
    agent = _copy_agent(tmp_path)
    (agent / "agent-card.json").write_text("not-json\n", encoding="utf-8")
    captured = _assert_clean_error(main(["std", "run", "--agents", str(tmp_path), "--ids", "T1-001"]), capsys, "not valid JSON")
    assert "not valid JSON" in captured.err
    assert "not valid JSON" not in captured.out


def test_agent_dir_invalid_trace_exits_2(tmp_path, capsys):
    agent = _copy_agent(tmp_path)
    next((agent / "traces").glob("*")).write_text("{no\n", encoding="utf-8")
    captured = _assert_clean_error(main(["std", "run", "--agents", str(tmp_path), "--ids", "T1-001"]), capsys, "not valid JSON")
    assert "not valid JSON" in captured.err
    assert "not valid JSON" not in captured.out


def test_agent_dir_bom_card_and_trace_still_run(tmp_path, capsys):
    agent = _copy_agent(tmp_path)
    for path in (agent / "agent-card.json", agent / "tools.json", next((agent / "traces").glob("*"))):
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert main(["std", "run", "--agents", str(tmp_path), "--ids", "T1-001"]) == 0
    assert "Traceback" not in capsys.readouterr().out


def test_agent_flag_does_not_load_a_broken_sibling(tmp_path, capsys):
    _copy_agent(tmp_path, "good")
    bad = _copy_agent(tmp_path, "bad")
    (bad / "agent-card.json").write_text("not-json\n", encoding="utf-8")
    assert main(["std", "run", "--agents", str(tmp_path), "--agent", "good", "--ids", "T1-001"]) == 0
    assert "Traceback" not in capsys.readouterr().out


def test_otlp_and_card_accept_utf8_bom(tmp_path, capsys):
    trace = tmp_path / "trace.otlp.json"
    card = tmp_path / "agent-card.json"
    trace.write_bytes(b"\xef\xbb\xbf" + TRACE.read_bytes())
    card.write_bytes(b"\xef\xbb\xbf" + (AGENT / "agent-card.json").read_bytes())
    assert main(["std", "run", "--otlp", str(trace), "--card", str(card), "--ids", "T1-001"]) == 0
    assert "Traceback" not in capsys.readouterr().out


def test_report_rejects_unusable_results(tmp_path, capsys):
    missing_shape = tmp_path / "shape.json"
    missing_shape.write_text('{"foo": 1}\n', encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("not-json\n", encoding="utf-8")
    binary = tmp_path / "bin.json"
    binary.write_bytes(b"\xff\xfe")
    for path, needle in (
        (bad, "not valid JSON"),
        (missing_shape, "not a saved"),
        (tmp_path, "not a file"),
        (binary, "not UTF-8"),
    ):
        _assert_clean_error(main(["report", "--input", str(path)]), capsys, needle)


def test_report_unreadable_input_exits_2(tmp_path, capsys):
    saved = tmp_path / "results.json"
    saved.touch()
    # Simulate a read failure even when the test runner can bypass file permissions.
    with patch.object(Path, "read_text", side_effect=PermissionError(13, "Permission denied")):
        code = main(["report", "--input", str(saved)])

    captured = _assert_clean_error(code, capsys, "could not read", str(saved), "Permission denied")
    assert captured.out == ""


def test_report_rejects_directory_output(tmp_path, capsys):
    saved = tmp_path / "results.json"
    saved.write_text('{"mode": "examples", "results": {}}', encoding="utf-8")
    destination = tmp_path / "reports"
    destination.mkdir()

    code = main(["report", "--input", str(saved), "--out", str(destination)])

    captured = _assert_clean_error(code, capsys, "could not write report")
    assert str(destination) in captured.err
    assert captured.out == ""


def test_std_import_rejects_directory_mapping(tmp_path, capsys):
    code = main(["std", "import", "--map", str(tmp_path), str(LOG)])

    _assert_clean_error(code, capsys, str(tmp_path), "could not read mapping file")


def test_std_import_rejects_non_utf8_mapping(tmp_path, capsys):
    mapping = tmp_path / "mapping.json"
    mapping.write_text('{"dialect": "langgraph_msgs"}', encoding="utf-16")

    code = main(["std", "import", "--map", str(mapping), str(LOG)])

    _assert_clean_error(code, capsys, str(mapping), "not UTF-8")


def test_std_import_accepts_flags_before_the_file(tmp_path, capsys):
    out = tmp_path / "out.otlp.jsonl"
    assert main(["std", "import", "--dialect", "langgraph_msgs", "--out", str(out), str(LOG)]) == 0
    assert out.is_file()
    assert "Traceback" not in capsys.readouterr().out + capsys.readouterr().err


def test_std_run_rejects_a_trailing_trace_path(capsys):
    for argv in (
        ["std", "run", "--ids", "T1-005", "mytrace.json"],
        ["std", "run", "mytrace.json"],
    ):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = int(exc.code or 0)
        captured = capsys.readouterr()
        assert code == 2
        assert "unrecognized arguments: mytrace.json" in captured.err
        assert "Traceback" not in captured.out + captured.err


def test_std_diff_accepts_utf8_bom(tmp_path, capsys):
    verdicts = tmp_path / "v.json"
    assert main(["std", "run", "--otlp", str(TRACE), "--ids", "T1-001", "--json", str(verdicts)]) == 0
    bom = tmp_path / "v-bom.json"
    bom.write_bytes(b"\xef\xbb\xbf" + verdicts.read_bytes())
    assert main(["std", "diff", str(verdicts), str(bom)]) == 0
    assert "Traceback" not in capsys.readouterr().out
