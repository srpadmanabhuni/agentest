"""JSON Lines trace readers split records only on record delimiters.

U+0085, U+2028 and U+2029 are valid unescaped characters inside JSON strings (RFC 8259),
and TraceBuilder writes them unchanged because it uses ensure_ascii=False.
"""

import json

import pytest

from agentest import mcp_server
from agentest.mock_agent import MockAgent
from agentest.standards.emit import TraceBuilder
from agentest.standards.importers import read_native
from agentest.standards.otel import read_otlp_file
from agentest.standards.scan import find_traces
from agentest.standards.trace_import import read_json_values


def _docs(text):
    return [TraceBuilder("support-agent", input_text=text, input_id=f"case-{i}").build() for i in range(2)]


def _body(docs, newline="\n"):
    return newline.join(json.dumps(d, ensure_ascii=False) for d in docs) + newline


def _write(path, docs, newline="\n", bom=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + _body(docs, newline).encode("utf-8"))
    return path


@pytest.mark.parametrize("sep", ["\u0085", "\u2028", "\u2029"], ids=["U+0085", "U+2028", "U+2029"])
def test_emitted_jsonl_roundtrips_unicode_separators(tmp_path, sep):
    path = tmp_path / "run.otlp.jsonl"
    text = f"first part{sep}second part"
    traces = [TraceBuilder("support-agent", input_text=text, input_id=f"case-{i}") for i in range(2)]
    for trace in traces:
        trace.write(path)
    assert sep in path.read_text(encoding="utf-8")
    expected = [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]
    loaded = read_otlp_file(path)
    assert len(loaded) == 2
    assert loaded == expected
    for doc in loaded:
        attrs = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]
        messages = next(a["value"]["stringValue"] for a in attrs if a["key"] == "gen_ai.input.messages")
        assert json.loads(messages)[0]["parts"][0]["content"] == text


READERS = {
    "otlp": read_otlp_file,
    "native": read_native,
    "import": read_json_values,
}


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
@pytest.mark.parametrize("reader", sorted(READERS))
def test_trace_readers_preserve_unicode_separators(tmp_path, reader, newline):
    docs = _docs("first part\u2028second part\u2029third part\u0085fourth part")
    path = _write(tmp_path / "run.otlp.jsonl", docs, newline, bom=True)
    assert READERS[reader](path) == docs


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_mock_agent_preserves_unicode_separators(tmp_path, newline):
    docs = _docs("first part\u2028second part")
    _write(tmp_path / "traces" / "run.otlp.jsonl", docs, newline)
    assert MockAgent(tmp_path)._docs == {"p00": docs[0], "p01": docs[1]}


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_folder_scan_finds_traces_with_unicode_separators(tmp_path, newline):
    docs = _docs("first part\u2028second part")
    path = _write(tmp_path / "run.otlp.jsonl", [{"resourceLogs": []}, *docs], newline)
    assert find_traces(tmp_path) == [path]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_mcp_file_accepts_unicode_separators(tmp_path, newline):
    path = _write(tmp_path / "run.otlp.jsonl", _docs("first part\u2028second part"), newline)
    assert mcp_server._check_otlp_shape(path) is None


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_mcp_inline_accepts_unicode_separators(tmp_path, newline):
    docs = _docs("first part\u2028second part")
    out = mcp_server._write_inline(_body(docs, newline), tmp_path, "inline.otlp.jsonl")
    assert [json.loads(line) for line in out.read_text(encoding="utf-8").split("\n") if line] == docs


def test_jsonl_readers_still_reject_broken_records(tmp_path):
    path = tmp_path / "broken.otlp.jsonl"
    good = json.dumps(_docs("hello")[0])
    path.write_text(good + "\n" + '{"resourceSpans": ' + "\n", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        read_otlp_file(path)
    with pytest.raises(ValueError):
        read_native(path)
