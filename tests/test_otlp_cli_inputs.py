"""``agentest std run --otlp`` reports a bad path or bad JSON and exits 2.

A missing file used to raise FileNotFoundError, a directory IsADirectoryError, and
invalid JSON JSONDecodeError. read_otlp_file itself still raises JSONDecodeError;
only the CLI turns that into exit 2 for this command.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards.importers import is_write_from_tools
from agentest.standards.otel import read_otlp_file

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "otlp"
TRACE = FIX / "ticket_current.otlp.json"


@pytest.mark.parametrize(("extra", "status"), [([], 0), (["--agent", "absent"], 2)])
def test_staged_otlp_files_last_only_for_the_command(tmp_path, monkeypatch, extra, status):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    trace = tmp_path / TRACE.name
    trace.write_bytes(TRACE.read_bytes())
    assert main(["std", "run", "--otlp", str(trace), *extra]) == status
    assert trace.read_bytes() == TRACE.read_bytes()
    assert not list(tmp_path.glob("agentest-otlp-*"))


def test_staged_otlp_files_removed_if_reading_fails(tmp_path, monkeypatch):
    import tempfile

    from agentest.standards import cli

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    def fail(agents, out):
        assert (agents["otlp_agent"].dir / "000.otlp.json").read_bytes() == TRACE.read_bytes()
        raise RuntimeError("interrupted")

    monkeypatch.setattr(cli, "_semconv_notes", fail)
    with pytest.raises(RuntimeError, match="interrupted"):
        main(["std", "run", "--otlp", str(TRACE)])
    assert not list(tmp_path.glob("agentest-otlp-*"))


@pytest.mark.parametrize("fail_write", [False, True])
def test_converted_trace_staging_is_temporary(tmp_path, monkeypatch, fail_write):
    import tempfile

    from agentest.standards import trace_import

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    export = Path(__file__).resolve().parents[1] / "examples" / "import_traces" / "otel-genai.json"
    command = ["std", "run", "--from", "otel", str(export)]
    if fail_write:
        def fail(docs, out):
            out.write_text("partial")
            raise OSError("write failed")

        monkeypatch.setattr(trace_import, "write", fail)
        with pytest.raises(OSError, match="write failed"):
            main(command)
    else:
        assert main(command) == 0
    assert not list(tmp_path.glob("agentest-import-*"))
    assert not list(tmp_path.glob("agentest-otlp-*"))


def test_missing_otlp_path_exits_2(tmp_path, capsys):
    missing = tmp_path / "no-such.otlp.jsonl"
    assert main(["std", "run", "--otlp", str(missing)]) == 2
    err = capsys.readouterr()
    assert "is not a file" in err.out
    assert "Traceback" not in err.out and "Traceback" not in err.err


def test_otlp_directory_exits_2(tmp_path, capsys):
    assert main(["std", "run", "--otlp", str(tmp_path)]) == 2
    assert "is not a file" in capsys.readouterr().out


def test_missing_card_and_tools_exit_2(tmp_path, capsys):
    assert main(["std", "run", "--otlp", str(TRACE), "--card", str(tmp_path / "no-card.json")]) == 2
    assert "no-card.json" in capsys.readouterr().out
    assert main(["std", "run", "--otlp", str(TRACE), "--tools", str(tmp_path / "no-tools.json")]) == 2
    assert "no-tools.json" in capsys.readouterr().out


def test_invalid_otlp_json_exits_2(tmp_path, capsys):
    bad = tmp_path / "bad.otlp.json"
    bad.write_text("{no\n", encoding="utf-8")
    assert main(["std", "run", "--otlp", str(bad)]) == 2
    assert "not valid JSON" in capsys.readouterr().out


def test_invalid_card_and_tools_json_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{no\n", encoding="utf-8")
    assert main(["std", "run", "--otlp", str(TRACE), "--card", str(bad)]) == 2
    assert "not valid JSON" in capsys.readouterr().out
    assert main(["std", "run", "--otlp", str(TRACE), "--tools", str(bad)]) == 2
    assert "not valid JSON" in capsys.readouterr().out


def test_valid_otlp_json_still_runs(capsys):
    assert main(["std", "run", "--otlp", str(TRACE), "--ids", "T2-001", "--format", "md"]) == 0
    out = capsys.readouterr().out
    assert "T2-001" in out
    assert "Traceback" not in out


@pytest.mark.parametrize("shape", ["result", "json-rpc-response", "inspector-export"])
def test_tools_list_result_and_response(tmp_path, capsys, shape):
    result = json.loads((FIX / "ticket_tools.json").read_text(encoding="utf-8"))
    payload = {"result": result, "json-rpc-response": {"jsonrpc": "2.0", "id": 1, "result": result}, "inspector-export": {"result": result}}[shape]
    tools = tmp_path / "tools.json"
    tools.write_text(json.dumps(payload), encoding="utf-8")

    assert main(["std", "run", "--otlp", str(TRACE), "--tools", str(tools), "--ids", "T5-001", "--format", "md"]) == 0
    assert ("| [T5-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T5-001.md) | pass | all tools declared |") in capsys.readouterr().out

    is_write = is_write_from_tools(tools)
    assert is_write.declared == {"lookup", "file_ticket"}
    assert not is_write("lookup")
    assert is_write("file_ticket")


def test_reader_still_raises_json_decode_error(tmp_path):
    bad = tmp_path / "bad.otlp.json"
    bad.write_text("{no\n", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        read_otlp_file(bad)
