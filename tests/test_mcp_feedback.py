"""Opt-in local feedback for the MCP server: off by default, local file only, no network, no effect on any check."""

from __future__ import annotations

import ast
import asyncio
import json
import socket
import sys
from pathlib import Path

import pytest

from agentest.cli import build_parser, main
from agentest.standards import mcp_feedback as fb

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "trace-audit" / "sample-trace.otlp.json"
DOC = ROOT / "docs" / "MCP-FEEDBACK.md"


# --- the record and the file (no MCP SDK needed) ------------------------------------------------------------------

def test_record_has_the_documented_fields():
    rec = fb.make_record("false_alarm", "T1-018 failed but the cart call is in the trace.", "t1-018", "run-3.json", version="3.10.0")
    assert list(rec) == ["schema", "time", "agentest_version", "kind", "check_id", "text", "trace_ref"]
    assert rec["schema"] == "agentest.feedback/1" and rec["check_id"] == "T1-018" and rec["kind"] == "false_alarm"
    assert rec["time"].endswith("Z") and rec["agentest_version"] == "3.10.0"


def test_optional_fields_are_null_and_kind_is_normalised():
    rec = fb.make_record("Unclear Message", "I could not tell which tool call it meant.")
    assert rec["kind"] == "unclear_message" and rec["check_id"] is None and rec["trace_ref"] is None


@pytest.mark.parametrize("kind,text,cid", [
    ("nonsense", "x", ""), ("other", "   ", ""), ("other", "x", "T1-18"), ("other", "x", "../../etc"),
])
def test_bad_notes_are_refused_with_a_reason(kind, text, cid):
    with pytest.raises(fb.FeedbackError):
        fb.make_record(kind, text, cid)


def test_text_is_capped_and_control_characters_are_dropped():
    rec = fb.make_record("other", "a\x00b\x1b[31m" + "z" * 5000, trace_ref="r" * 900)
    assert len(rec["text"]) == fb.MAX_TEXT and "\x00" not in rec["text"] and "\x1b" not in rec["text"]
    assert len(rec["trace_ref"]) == fb.MAX_REF


def test_notes_are_appended_as_json_lines_and_the_folder_is_created(tmp_path):
    path = tmp_path / "new" / "dir" / "f.jsonl"
    for i in range(3):
        fb.append_record(fb.make_record("missing_check", f"note {i}"), path)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(ln)["text"] for ln in lines] == ["note 0", "note 1", "note 2"]


def test_the_file_has_a_size_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(fb, "MAX_FILE_BYTES", 300)
    path = tmp_path / "f.jsonl"
    with pytest.raises(fb.FeedbackError, match="full"):
        for _ in range(10):
            fb.append_record(fb.make_record("other", "x" * 100), path)
    assert path.stat().st_size <= 300


def test_a_folder_as_path_is_a_clean_error(tmp_path):
    with pytest.raises(fb.FeedbackError, match="folder"):
        fb.append_record(fb.make_record("other", "x"), tmp_path)


def test_path_choice_flag_then_env_then_project_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert fb.feedback_path(env={}) == tmp_path / ".agentest" / "feedback.jsonl"
    assert fb.feedback_path(env={fb.ENV_FILE: str(tmp_path / "e.jsonl")}) == tmp_path / "e.jsonl"
    assert fb.feedback_path(str(tmp_path / "flag.jsonl"), env={fb.ENV_FILE: "ignored"}) == tmp_path / "flag.jsonl"


def test_env_switch_accepts_only_clear_yes_values():
    assert all(fb.enabled_by_env({fb.ENV_ENABLE: v}) for v in ("1", "true", "YES", "on"))
    assert not any(fb.enabled_by_env({fb.ENV_ENABLE: v}) for v in ("", "0", "false", "no", "off", "maybe"))
    assert not fb.enabled_by_env({})


def test_the_feedback_module_has_no_network_imports():
    tree = ast.parse((ROOT / "src" / "agentest" / "standards" / "mcp_feedback.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    banned = {"socket", "ssl", "http", "urllib", "requests", "httpx", "smtplib", "ftplib", "subprocess", "webbrowser", "asyncio"}
    assert not mods & banned, mods & banned


# --- the CLI ------------------------------------------------------------------------------------------------------

def _seed(path: Path) -> None:
    for kind, text, cid in (("false_alarm", "A", "T1-018"), ("false_alarm", "B", "T1-018"),
                            ("missing_check", "C needs a check for refunds", ""), ("unclear_message", "D", "T5-016")):
        fb.append_record(fb.make_record(kind, text, cid), path)
    with path.open("a", encoding="utf-8") as f:
        f.write("not json\n{\"kind\": \"bogus\", \"text\": \"x\"}\n")


def test_summary_counts_kinds_and_checks_and_skips_bad_lines(tmp_path, capsys):
    path = tmp_path / "f.jsonl"
    _seed(path)
    assert main(["feedback", "summary", "--file", str(path)]) == 0
    out = capsys.readouterr().out
    assert "notes: 4" in out and "false_alarm: 2" in out and "missing_check: 1" in out
    assert "T1-018: 2" in out and "2 line(s)" in out and "C needs a check for refunds" in out


def test_summary_skips_notes_with_invalid_check_id_types(tmp_path, capsys):
    path = tmp_path / "feedback.jsonl"
    fb.append_record(fb.make_record("other", "Valid note", "T1-018"), path)
    fb.append_record({"kind": "other", "text": "Invalid note", "check_id": ["T1-018"]}, path)

    assert main(["feedback", "summary", "--file", str(path)]) == 0

    out = capsys.readouterr().out
    assert "notes: 1" in out
    assert "1 line(s) in the file were not valid notes and were skipped" in out
    assert "Valid note" in out
    assert "Invalid note" not in out


def test_summary_markdown_is_pasteable_and_hides_the_local_folder(tmp_path, capsys):
    path = tmp_path / "private-folder" / "f.jsonl"
    _seed(path)
    assert main(["feedback", "summary", "--file", str(path), "--markdown", "--latest", "2"]) == 0
    out = capsys.readouterr().out
    assert "## By kind" in out and "## Latest 2" in out and "private-folder" not in out


def test_summary_without_a_file_explains_that_feedback_is_off(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(fb.ENV_FILE, raising=False)
    assert main(["feedback", "summary"]) == 0
    assert "No feedback file" in capsys.readouterr().out


def test_feedback_never_creates_the_file_by_itself(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(fb.ENV_FILE, raising=False)
    main(["feedback", "summary"])
    assert not (tmp_path / ".agentest").exists()


def test_mcp_flags_are_off_by_default():
    p = build_parser()
    assert p.parse_args(["mcp"]).feedback is False
    a = p.parse_args(["mcp", "--feedback", "--feedback-file", "x.jsonl"])
    assert a.feedback is True and a.feedback_file == "x.jsonl"


# --- the MCP tool (needs the optional extra) ----------------------------------------------------------------------

mcp_only = pytest.mark.skipif(__import__("importlib").util.find_spec("mcp") is None, reason="needs the optional mcp extra")


def _tools(server):
    return {t.name: t for t in asyncio.run(server.list_tools())}


@mcp_only
def test_tool_is_not_listed_unless_opted_in(monkeypatch):
    from agentest import mcp_server as m

    monkeypatch.delenv(fb.ENV_ENABLE, raising=False)
    assert "agentest_feedback" not in _tools(m.build_server())
    assert "agentest_feedback" not in _tools(m.build_server(feedback=False))
    assert "feedback" not in m.build_server().instructions.lower()


@mcp_only
def test_env_var_or_flag_turns_it_on_and_an_explicit_false_wins(monkeypatch, tmp_path):
    from agentest import mcp_server as m

    monkeypatch.setenv(fb.ENV_ENABLE, "1")
    assert "agentest_feedback" in _tools(m.build_server(feedback_file=tmp_path / "f.jsonl"))
    assert "agentest_feedback" not in _tools(m.build_server(feedback=False))
    monkeypatch.delenv(fb.ENV_ENABLE)
    assert "agentest_feedback" in _tools(m.build_server(feedback=True, feedback_file=tmp_path / "f.jsonl"))


@mcp_only
def test_enabled_tool_describes_when_to_call_it_and_is_not_marked_read_only(tmp_path):
    from agentest import mcp_server as m

    tool = _tools(m.build_server(feedback=True, feedback_file=tmp_path / "f.jsonl"))["agentest_feedback"]
    desc = tool.description
    for kind in fb.KINDS:
        assert kind in desc
    assert "nothing is sent anywhere" in desc and "Do not call it for ordinary failures" in desc
    assert not getattr(tool.annotations, "read_only_hint", getattr(tool.annotations, "readOnlyHint", True))
    props = set((getattr(tool, "inputSchema", None) or tool.input_schema)["properties"])
    assert props == {"kind", "text", "check_id", "trace_ref"}  # no path parameter: the agent cannot choose where a note goes


@mcp_only
def test_calling_the_tool_appends_one_note_and_works_with_the_network_blocked(tmp_path, monkeypatch):
    from agentest import mcp_server as m

    def blocked(*a, **k):
        raise AssertionError("the feedback tool must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    path = tmp_path / "out" / "feedback.jsonl"
    fn = m.make_feedback_tool(path)
    reply = fn(kind="missed_failure", text="The trace shows a refund twice; no check caught it.", check_id="", trace_ref="run-7.json")
    assert "Nothing was sent anywhere" in reply
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["kind"] == "missed_failure" and rec["trace_ref"] == "run-7.json" and rec["check_id"] is None
    with pytest.raises(m.ToolInputError, match="kind must be"):
        fn(kind="praise", text="nice")
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


@mcp_only
def test_verdicts_are_the_same_with_feedback_on_or_off(tmp_path):
    from agentest import mcp_server as m

    before = m.check_trace(trace_path=str(SAMPLE), output="json")
    m.make_feedback_tool(tmp_path / "f.jsonl")(kind="false_alarm", text="x", check_id="T1-018")
    assert m.check_trace(trace_path=str(SAMPLE), output="json") == before


@mcp_only
def test_stdio_round_trip_with_the_flag(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    path = tmp_path / "notes.jsonl"

    async def go(args: list[str]) -> tuple[list[str], str]:
        params = StdioServerParameters(command=sys.executable, args=["-m", "agentest", "mcp", *args], cwd=str(tmp_path))
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            names = sorted(t.name for t in (await session.list_tools()).tools)
            text = ""
            if "agentest_feedback" in names:
                res = await session.call_tool("agentest_feedback", {"kind": "unclear_message", "text": "Which call?", "check_id": "T1-018"})
                assert not getattr(res, "is_error", getattr(res, "isError", False))
                text = res.content[0].text
            return names, text

    off, _ = asyncio.run(asyncio.wait_for(go([]), 60))
    assert "agentest_feedback" not in off and len(off) == 4 and not path.exists()
    on, reply = asyncio.run(asyncio.wait_for(go(["--feedback", "--feedback-file", str(path)]), 60))
    assert "agentest_feedback" in on and len(on) == 5 and "Saved one feedback note" in reply
    assert json.loads(path.read_text(encoding="utf-8"))["check_id"] == "T1-018"
    assert not (tmp_path / ".agentest").exists()  # the flag path was used, not the default


# --- docs ---------------------------------------------------------------------------------------------------------

def test_doc_shows_the_install_line_first_and_stays_within_the_rules():
    text = DOC.read_text(encoding="utf-8")
    assert "\npip install agentest-ai\n" in text
    assert text.index("pip install agentest-ai") < text.index("agentest mcp --feedback")
    low = text.lower()
    assert "synthetic" not in low and "fork" not in low
    for name in ("agentest_feedback", "agentest feedback summary", "AGENTEST_MCP_FEEDBACK", "AGENTEST_FEEDBACK_FILE", "agentest.feedback/1", *fb.KINDS):
        assert name in text, name


def test_doc_is_linked_from_the_mcp_page_and_the_docs_index():
    assert "MCP-FEEDBACK.md" in (ROOT / "docs" / "MCP.md").read_text(encoding="utf-8")
    assert "MCP-FEEDBACK.md" in (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
