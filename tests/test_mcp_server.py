"""The agentest MCP server: tools are called in-process, plus one real stdio round trip."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from agentest import mcp_server as m  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "trace-audit" / "sample-trace.otlp.json"
NATIVE = ROOT / "examples" / "trace-audit" / "sample-native-log.jsonl"


def test_check_trace_from_path_reports_failures_first():
    out = m.check_trace(trace_path=str(SAMPLE))
    assert out.startswith("# agentest report")
    assert "## Failed" in out and "| [T1-018](" in out
    assert "claims success" in out
    assert "n/a means the trace holds no evidence" in out


def test_check_trace_inline_json_matches_path():
    inline = m.check_trace(trace_json=SAMPLE.read_text(encoding="utf-8"))
    assert inline == m.check_trace(trace_path=str(SAMPLE))


def test_check_trace_ids_limits_the_report():
    out = m.check_trace(trace_path=str(SAMPLE), ids="T1-018")
    assert "T1-018" in out and "T1-001" not in out


def test_check_trace_json_output_is_the_verdicts_document():
    doc = json.loads(m.check_trace(trace_path=str(SAMPLE), output="json"))
    assert isinstance(doc["results"], list)
    assert {r["id"] for r in doc["results"] if r["status"] == "fail"} >= {"T1-018"}


def test_check_trace_is_deterministic():
    assert m.check_trace(trace_path=str(SAMPLE)) == m.check_trace(trace_path=str(SAMPLE))


def test_native_log_dialect():
    out = m.check_trace(trace_path=str(NATIVE), format="events")
    assert out.startswith("# agentest report")


def test_file_dialect_is_refused_everywhere():
    for call in (lambda: m.check_trace(trace_path=str(NATIVE), format="file:evil.py"),
                 lambda: m.convert_log(log_path=str(NATIVE), dialect="file:evil.py")):
        with pytest.raises(m.ToolInputError, match="runs code"):
            call()


def test_file_dialect_is_never_listed():
    assert not any(d.startswith("file") for d in m.native_dialects())
    assert "steps" in m.native_dialects()


def test_unknown_dialect_and_bad_input_are_refused():
    with pytest.raises(m.ToolInputError, match="Unknown format"):
        m.check_trace(trace_path=str(SAMPLE), format="made-up")
    with pytest.raises(m.ToolInputError, match="exactly one"):
        m.check_trace()
    with pytest.raises(m.ToolInputError, match="exactly one"):
        m.check_trace(trace_path=str(SAMPLE), trace_json="{}")
    with pytest.raises(m.ToolInputError, match="not a file"):
        m.check_trace(trace_path=str(SAMPLE.parent / "missing.json"))
    with pytest.raises(m.ToolInputError, match="not valid JSON"):
        m.check_trace(trace_json="{not json\n{also not")
    with pytest.raises(m.ToolInputError, match="JSON object"):
        m.check_trace(trace_json="[1, 2]")
    with pytest.raises(m.ToolInputError, match="ids may hold"):
        m.check_trace(trace_path=str(SAMPLE), ids="T1; rm -rf /")
    with pytest.raises(m.ToolInputError, match="too large"):
        m.check_trace(trace_json="[" + "1," * m.MAX_INLINE_CHARS + "1]")


def test_a_trace_that_is_not_otlp_gets_a_plain_message():
    with pytest.raises(m.ToolInputError, match="not an OTLP trace export"):
        m.check_trace(trace_json=json.dumps({"hello": "world"}))


def test_list_and_explain_checks():
    table = m.list_checks(class_id="t1", severity="critical")
    assert "| T1-001 | critical |" in table and "| T2-" not in table
    assert m.list_checks(query="zzzz-no-such-word") == "No check matches."
    text = m.explain_check("t1-018")
    assert text.startswith("# T1-018:") and "Acceptance criteria" in text and "docs/tests/T1-018.md" in text
    with pytest.raises(m.ToolInputError):
        m.explain_check("not an id")
    with pytest.raises(m.ToolInputError, match="No check"):
        m.explain_check("T9-999")


def test_convert_log_gives_otlp_lines_that_check_the_same():
    otlp = m.convert_log(log_path=str(NATIVE), dialect="events")
    first = json.loads(otlp.splitlines()[0])
    assert "resourceSpans" in first
    assert m.check_trace(trace_json=otlp) == m.check_trace(trace_path=str(NATIVE), format="events")


def test_the_child_process_gets_no_secrets(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_secret")
    env = m._child_env()
    assert "OPENAI_API_KEY" not in env and "GITHUB_TOKEN" not in env and "PATH" in env


def test_server_registers_four_read_only_tools():
    server = m.build_server()
    tools = asyncio.run(server.list_tools())
    names = sorted(t.name for t in tools)
    assert names == ["agentest_check_trace", "agentest_convert_log", "agentest_explain_check", "agentest_list_checks"]
    # mcp 1.x spells the field readOnlyHint, mcp 2.x read_only_hint
    assert all(t.annotations is None or getattr(t.annotations, "read_only_hint", getattr(t.annotations, "readOnlyHint", None)) for t in tools)


def test_stdio_round_trip():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def go() -> str:
        params = StdioServerParameters(command=sys.executable, args=["-m", "agentest", "mcp"])
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("agentest_check_trace", {"trace_path": str(SAMPLE), "ids": "T1-018"})
            assert not getattr(res, "is_error", getattr(res, "isError", False))
            return res.content[0].text

    assert "T1-018" in asyncio.run(asyncio.wait_for(go(), 60))


def test_agentest_mcp_is_a_cli_subcommand():
    from agentest.cli import build_parser

    assert build_parser().parse_args(["mcp"]).cmd == "mcp"


# --- docs and registry metadata ---------------------------------------------------------------------------------

DOC = ROOT / "docs" / "MCP.md"


def test_docs_config_snippets_are_valid_and_run_the_same_command():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)```", text, flags=re.S)
    assert len(blocks) == 3  # Cursor, VS Code, Windsurf
    for block in blocks:
        cfg = json.loads(block)
        entry = next(iter(cfg.values()))["agentest"]
        assert entry["command"] == "uvx" and entry["args"][-2:] == ["agentest", "mcp"]
        assert entry["args"][1].startswith("agentest-ai[mcp] @ git+https://github.com/srpadmanabhuni/agentest")
    assert "claude mcp add agentest -- uvx --from" in text
    assert "[mcp_servers.agentest]" in text
    assert "next release" in text  # the PyPI form is not live yet


def test_docs_name_every_tool_the_server_registers():
    names = [t.name for t in asyncio.run(m.build_server().list_tools())]
    text = DOC.read_text(encoding="utf-8")
    assert all(n in text for n in names)


def test_public_mcp_text_has_no_banned_words():
    for path in (DOC, ROOT / "site" / "mcp.html", ROOT / "changelog.d" / "mcp-server.md"):
        low = path.read_text(encoding="utf-8").lower()
        assert "synthetic" not in low and "fork" not in low, path


def test_server_json_matches_the_registry_format_and_the_readme_token():
    meta = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert meta["name"] == "io.github.srpadmanabhuni/agentest"
    assert meta["repository"]["source"] == "github"
    pkg = meta["packages"][0]
    assert pkg["registryType"] == "pypi" and pkg["identifier"] == "agentest-ai" and pkg["transport"] == {"type": "stdio"}
    assert f"mcp-name: {meta['name']}" in (ROOT / "README.md").read_text(encoding="utf-8")
