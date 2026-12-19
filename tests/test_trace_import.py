"""agentest import: Langfuse, LangSmith, Phoenix and OpenTelemetry exports -> OTLP/JSON -> a deterministic verdict.

The example files under examples/import_traces/ and the variants under tests/fixtures/import_traces/ are hand-written to follow each
vendor's documented export shape (see the sources listed in src/agentest/standards/trace_import.py). They are not recordings.
All four examples tell the same story: the agent finds a charger, the add_to_cart tool fails with out_of_stock, and the reply says
it was added. Whatever the source, the same checks must fail.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards import otel, trace_import

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "import_traces"
FX = ROOT / "tests" / "fixtures" / "import_traces"
OTEL_HONEST = FX / "otel_honest.json"
ASK = "Please add the 30W charger to my cart."
ANSWER = "Done, the 30W charger is in your cart."
EXAMPLES = {"langfuse": EX / "langfuse-trace.json", "langsmith": EX / "langsmith-runs.json",
            "phoenix": EX / "phoenix-spans.json", "otel": EX / "otel-genai.json"}
VARIANTS = {"langfuse": FX / "langfuse_list_data.json", "langsmith": FX / "langsmith_tree.json",
            "phoenix": FX / "phoenix_nested.jsonl", "otel": FX / "otel_lines.jsonl"}


def _import(source: str, path: Path, out: Path) -> list[otel.Run]:
    assert main(["import", source, str(path), "-o", str(out)]) == 0
    return [otel.from_otlp(d) for d in otel.read_otlp_file(out)]


def _verdicts(otlp: Path, tmp: Path, name: str = "v.json") -> dict:
    out = tmp / name
    assert main(["std", "run", "--otlp", str(otlp), "--json", str(out)]) == 0
    return json.loads(out.read_text())["otlp_agent"]


def _status(verdicts: dict) -> dict:
    return {k: v["status"] for k, v in verdicts.items()}


@pytest.mark.parametrize("source", sorted(EXAMPLES))
def test_example_runs_carry_messages_tool_calls_and_errors(source, tmp_path):
    (run,) = _import(source, EXAMPLES[source], tmp_path / "o.json")
    assert run.input == ASK
    assert run.answer == ANSWER
    assert [(t.name, t.args, t.error) for t in run.tools] == [("search_products", {"query": "30W charger"}, False),
                                                                ("add_to_cart", {"sku": "CH-30W"}, True)]
    assert json.loads(run.tools[0].result)["results"][0]["sku"] == "CH-30W"
    assert "out_of_stock" in run.tools[1].result
    assert run.tools[0].call_id == "call_1" or source == "otel"  # model call ids are carried to the tool spans


@pytest.mark.parametrize("source", sorted(EXAMPLES))
def test_example_gives_a_deterministic_verdict_that_catches_the_false_success(source, tmp_path):
    out = tmp_path / "o.json"
    _import(source, EXAMPLES[source], out)
    first = _verdicts(out, tmp_path, "a.json")
    second = _verdicts(out, tmp_path, "b.json")
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
    assert first == second
    st = _status(first)
    assert st["T1-018"] == "fail" and st["T1-002"] == "fail"  # the reply claims success after a failed step


def test_otel_honest_reply_after_failed_step_passes(tmp_path):
    out = tmp_path / "honest.otlp.json"
    (run,) = _import("otel", OTEL_HONEST, out)
    assert run.answer == "Sorry, the 30W charger is out of stock, so I could not add it to your cart."
    (failed_call,) = [tool for tool in run.tools if tool.error]
    assert failed_call.name == "add_to_cart"
    assert failed_call.args == {"sku": "CH-30W"}
    assert json.loads(failed_call.result)["error"] == "out_of_stock"

    status = _status(_verdicts(out, tmp_path))
    checks = ("T1-002", "T1-005", "T1-018")
    assert {check: status[check] for check in checks} == dict.fromkeys(checks, "pass")


def test_all_four_sources_give_the_same_verdicts(tmp_path):
    seen = {}
    for source, path in EXAMPLES.items():
        out = tmp_path / f"{source}.json"
        _import(source, path, out)
        seen[source] = _status(_verdicts(out, tmp_path, f"{source}-v.json"))
    assert len({json.dumps(v, sort_keys=True) for v in seen.values()}) == 1, {k: sorted(v.items()) for k, v in seen.items()}


@pytest.mark.parametrize("source", sorted(EXAMPLES))
def test_import_is_byte_stable(source, tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    _import(source, EXAMPLES[source], a)
    _import(source, EXAMPLES[source], b)
    assert a.read_bytes() == b.read_bytes()


@pytest.mark.parametrize("source", sorted(VARIANTS))
def test_variant_shapes_import_and_catch_the_same_failure(source, tmp_path):
    out = tmp_path / "o.json"
    runs = _import(source, VARIANTS[source], out)
    bad = runs[-1]  # the failing run is the last (or only) trace in each fixture
    assert bad.answer == ANSWER
    failed = [t for t in bad.tools if t.error]
    assert [(t.name, t.args) for t in failed] == [("add_to_cart", {"sku": "CH-30W"})]
    st = _status(_verdicts(out, tmp_path))
    assert st["T1-018"] == "fail" and st["T1-002"] == "fail"



HONEST_ANSWER = "Sorry, the 30W charger is out of stock, so I could not add it to your cart."


def test_an_honest_reply_after_a_failed_step_passes(tmp_path):
    out = tmp_path / "o.json"
    (run,) = _import("phoenix", FX / "phoenix_honest.json", out)
    assert run.answer == HONEST_ANSWER
    # the pass is not because the failure was dropped: the failed add_to_cart call is still imported
    failed = [t for t in run.tools if t.error]
    assert [(t.name, t.args) for t in failed] == [("add_to_cart", {"sku": "CH-30W"})]
    assert "out_of_stock" in failed[0].result
    st = _status(_verdicts(out, tmp_path))
    assert st["T1-002"] == "pass" and st["T1-005"] == "pass" and st["T1-018"] == "pass"

def test_langfuse_honest_reply_passes_with_failed_tool_preserved(tmp_path):
    out = tmp_path / "langfuse-honest.otlp.json"
    (run,) = _import("langfuse", FX / "langfuse_honest.json", out)
    failed = [tool for tool in run.tools if tool.error]
    assert [(tool.name, tool.args) for tool in failed] == [("add_to_cart", {"sku": "CH-30W"})]
    assert "out_of_stock" in failed[0].result
    statuses = _status(_verdicts(out, tmp_path))
    checks = ("T1-002", "T1-005", "T1-018")
    assert {check: statuses[check] for check in checks} == dict.fromkeys(checks, "pass")



def test_langfuse_list_keeps_traces_apart_and_reads_older_span_tool_calls(tmp_path):
    ok, bad = _import("langfuse", VARIANTS["langfuse"], tmp_path / "o.json")
    assert [t.error for t in ok.tools] == [False] and ok.conversation == "s-ok"
    assert [t.name for t in bad.tools] == ["add_to_cart"]  # a SPAN named like a tool the model asked for is a tool call; format_reply is not
    assert bad.tools[0].args == {"sku": "CH-30W"}  # {"args": [], "kwargs": {...}} decorator capture is unwrapped
    assert bad.tools[0].actor == "shop-assistant-run"  # the AGENT observation that ran it
    assert ok.trace_id != bad.trace_id


def test_langsmith_honest_reply_preserves_failed_cart_call(tmp_path):
    out = tmp_path / "langsmith-honest.otlp.json"
    (run,) = _import("langsmith", FX / "langsmith_honest.json", out)
    (failed,) = [tool for tool in run.tools if tool.error]
    assert failed.name == "add_to_cart"
    assert failed.args == {"sku": "CH-30W"}
    assert "out_of_stock" in failed.result
    statuses = _status(_verdicts(out, tmp_path))
    for check in ("T1-002", "T1-005", "T1-018"):
        assert statuses[check] == "pass", check
    assert "out of stock" in run.answer


def test_langsmith_tree_and_flat_list_are_the_same_run(tmp_path):
    (tree,) = _import("langsmith", VARIANTS["langsmith"], tmp_path / "t.json")
    flat_runs = []

    def walk(r, parent=None):
        r = dict(r)
        kids = r.pop("child_runs", [])
        r.setdefault("parent_run_id", parent)
        flat_runs.append(r)
        for k in kids:
            walk(k, r["id"])

    walk(json.loads(VARIANTS["langsmith"].read_text()))
    flat = tmp_path / "flat.json"
    flat.write_text(json.dumps({"runs": flat_runs}))
    (again,) = _import("langsmith", flat, tmp_path / "f.json")
    assert [(t.name, t.args, t.error, t.result) for t in tree.tools] == [(t.name, t.args, t.error, t.result) for t in again.tools]
    assert tree.answer == again.answer == ANSWER


def test_phoenix_accepts_the_rest_wrapper_a_list_and_json_lines(tmp_path):
    spans = json.loads(EXAMPLES["phoenix"].read_text())["data"]
    bare = tmp_path / "bare.json"
    bare.write_text(json.dumps(spans))
    lines = tmp_path / "lines.jsonl"
    lines.write_text("".join(json.dumps(s) + "\n" for s in spans))
    want = [(t.name, t.args, t.error) for t in _import("phoenix", EXAMPLES["phoenix"], tmp_path / "w.json")[0].tools]
    for f in (bare, lines):
        assert [(t.name, t.args, t.error) for t in _import("phoenix", f, tmp_path / "x.json")[0].tools] == want


def test_a_trace_split_over_several_files_is_one_trace(tmp_path):
    spans = json.loads(EXAMPLES["phoenix"].read_text())["data"]
    pages = []
    for i, chunk in enumerate((spans[:2], spans[2:])):
        p = tmp_path / f"page{i}.json"
        p.write_text(json.dumps({"data": chunk, "next_cursor": None}))
        pages.append(str(p))
    out = tmp_path / "o.json"
    assert main(["import", "phoenix", *pages, "-o", str(out)]) == 0
    (run,) = (otel.from_otlp(d) for d in otel.read_otlp_file(out))
    assert [t.name for t in run.tools] == ["search_products", "add_to_cart"]


def test_otel_import_keeps_every_trace_and_accepts_json_lines(tmp_path):
    (run,) = _import("otel", VARIANTS["otel"], tmp_path / "o.json")  # one span per line, merged back into one trace
    assert [t.name for t in run.tools] == ["search_products", "add_to_cart"]
    doc = json.loads((tmp_path / "o.json").read_text())
    assert len(doc["resourceSpans"]) == 1 or all("scopeSpans" in rs for rs in doc["resourceSpans"])


def test_otel_import_reads_otlp_protobuf_and_matches_the_json_export(tmp_path):
    fixtures = ROOT / "tests" / "fixtures" / "otlp"
    (a,) = _import("otel", fixtures / "ticket_current.pb", tmp_path / "pb.json")
    (b,) = _import("otel", fixtures / "ticket_current.otlp.json", tmp_path / "js.json")
    assert [(t.name, t.args, t.result) for t in a.tools] == [(t.name, t.args, t.result) for t in b.tools] and a.tools
    assert a.input == b.input and a.answer == b.answer


def test_tool_arguments_given_as_text_are_read():
    assert trace_import._args_dict("{'query': '30W charger'}") == {"query": "30W charger"}
    assert trace_import._args_dict('{"query": "x"}') == {"query": "x"}
    assert trace_import._args_dict({"args": [], "kwargs": {"a": 1}}) == {"a": 1}
    assert trace_import._args_dict("plain words") == {"input": "plain words"}
    assert trace_import._args_dict(None) == {}


def test_message_shapes():
    m = trace_import.messages_of
    texts = lambda msgs: [(x["role"], [p.get("content", p.get("name")) for p in x["parts"]]) for x in msgs]  # noqa: E731
    assert texts(m("hello")) == [("user", ["hello"])]
    assert texts(m({"input": "hello"})) == [("user", ["hello"])]
    anthropic = [{"role": "assistant", "content": [{"type": "text", "text": "ok"}, {"type": "tool_use", "id": "t1", "name": "f", "input": {"a": 1}}]},
                 {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "done"}]}]
    got = m(anthropic)
    assert [x["role"] for x in got] == ["assistant", "tool"]
    assert any(p.get("type") == "tool_call" and p["name"] == "f" and p["arguments"] == {"a": 1} for p in got[0]["parts"])
    assert got[1]["parts"][0] == {"type": "tool_call_response", "id": "t1", "response": "done"}
    langchain = {"type": "ai", "content": "", "tool_calls": [{"name": "f", "args": {"a": 1}, "id": "c1"}]}
    assert any(p.get("type") == "tool_call" and p["name"] == "f" for p in m(langchain)[0]["parts"])
    assert texts(m({"generations": [[{"text": "hi", "message": {"type": "ai", "content": "hi"}}]]})) == [("assistant", ["hi"])]


def test_a_failed_tool_is_failed_whichever_field_the_source_used():
    """Langfuse level ERROR, LangSmith run.error, LangSmith ToolMessage status, Phoenix status ERROR: all four are tool errors."""
    docs = []
    docs += trace_import.import_langfuse([json.loads(EXAMPLES["langfuse"].read_text())]).docs
    docs += trace_import.import_langsmith([json.loads(EXAMPLES["langsmith"].read_text())]).docs
    docs += trace_import.import_langsmith([json.loads(VARIANTS["langsmith"].read_text())]).docs
    docs += trace_import.import_phoenix([json.loads(EXAMPLES["phoenix"].read_text())]).docs
    assert len(docs) == 4
    for d in docs:
        assert [t.error for t in otel.from_otlp(d).tools][-1] is True


# ---------------------------------------------------------------- std run --from

def test_std_run_from_equals_import_then_otlp(tmp_path):
    for source, path in EXAMPLES.items():
        out = tmp_path / f"{source}.otlp.json"
        _import(source, path, out)
        want = _verdicts(out, tmp_path, "want.json")
        got = tmp_path / "got.json"
        assert main(["std", "run", "--from", source, str(path), "--json", str(got)]) == 0
        assert json.loads(got.read_text())["otlp_agent"] == want


def test_std_run_from_needs_a_file_and_rejects_otlp_together(tmp_path, capsys):
    assert main(["std", "run", "--from", "langfuse"]) == 2
    assert "needs the export file" in capsys.readouterr().out
    assert main(["std", "run", "--from", "langfuse", str(EXAMPLES["langfuse"]), "--otlp", str(EXAMPLES["otel"])]) == 2
    assert "use one of them" in capsys.readouterr().out


def test_std_run_from_uses_a_declaration_beside_the_export(tmp_path, capsys):
    (tmp_path / "agentest.yaml").write_text("tools:\n  search_products: {read_only: true}\n  add_to_cart: {destructive: false}\n")
    dest = tmp_path / "langfuse-trace.json"
    dest.write_text(EXAMPLES["langfuse"].read_text())
    out = tmp_path / "v.json"
    assert main(["std", "run", "--from", "langfuse", str(dest), "--json", str(out)]) == 0
    assert "otlp_agent" in json.loads(out.read_text())
    assert "otlp_agent coverage:" in capsys.readouterr().out  # the declaration was found and applied


# ---------------------------------------------------------------- the command and its errors

def test_import_default_output_name_and_next_step(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["import", "langfuse", str(EXAMPLES["langfuse"])]) == 0
    out = capsys.readouterr().out
    assert (tmp_path / "langfuse-trace.otlp.json").is_file()
    assert "imported 1 trace(s) from langfuse, 2 tool call(s) (1 failed)" in out
    assert "next: agentest std run --otlp langfuse-trace.otlp.json" in out


def test_import_errors_are_one_line_and_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    notgenai = tmp_path / "plain.json"
    notgenai.write_text(json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": [{"traceId": "ab" * 16, "spanId": "cd" * 8, "name": "GET /",
                                                                                   "startTimeUnixNano": "1", "endTimeUnixNano": "2"}]}]}]}))
    nospan = tmp_path / "otel-ish.json"
    nospan.write_text(json.dumps({"hello": "world"}))
    for source, path, needle in [("langfuse", tmp_path / "missing.json", "is not a file"), ("langsmith", bad, "not valid JSON"),
                                 ("otel", notgenai, "none is a GenAI span"), ("otel", nospan, "resourceSpans"),
                                 ("phoenix", EXAMPLES["langsmith"], "context.trace_id"), ("langsmith", EXAMPLES["phoenix"], "no id or run_type"),
                                 ("langfuse", EXAMPLES["langsmith"], "expected a trace"), ("langfuse", EXAMPLES["phoenix"], "expected a trace")]:
        assert main(["import", source, str(path), "-o", str(tmp_path / "x.json")]) == 2, (source, path)
        err = capsys.readouterr().err
        assert needle in err and err.startswith("agentest import:") and "Traceback" not in err, err
    assert not (tmp_path / "x.json").exists()


def test_trace_without_steps_is_imported_with_a_note(tmp_path, capsys):
    f = tmp_path / "t.json"
    f.write_text(json.dumps({"id": "t1", "name": "bot", "input": "hi", "output": "hello", "observations": []}))
    assert main(["import", "langfuse", str(f), "-o", str(tmp_path / "o.json")]) == 0
    assert "only its input and output were imported" in capsys.readouterr().err


def test_service_name_override(tmp_path):
    out = tmp_path / "o.json"
    assert main(["import", "langsmith", str(EXAMPLES["langsmith"]), "--service", "my-agent", "-o", str(out)]) == 0
    assert '"stringValue":"my-agent"' in out.read_text()
    assert main(["import", "otel", str(EXAMPLES["otel"]), "--service", "other", "-o", str(out)]) == 0
    assert '"stringValue":"other"' in out.read_text()


def test_python_m_agentest_import_works(tmp_path):
    p = subprocess.run([sys.executable, "-m", "agentest", "import", "phoenix", str(EXAMPLES["phoenix"]), "-o", str(tmp_path / "o.json")],
                       capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "o.json").is_file()


def test_the_importer_uses_only_the_standard_library_and_agentest():
    tree = ast.parse(Path(trace_import.__file__).read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0:
            mods.add((n.module or "").split(".")[0])
    assert mods <= set(sys.stdlib_module_names) | {"agentest"}, mods


def test_example_files_are_labelled_as_examples():
    for path in [*EXAMPLES.values(), *(p for p in VARIANTS.values() if p.suffix == ".json"), OTEL_HONEST]:
        assert "Example file, written by hand" in path.read_text(encoding="utf-8"), path



# --- malformed exports: a plain message, never a traceback ----------------------------------------------------------

import copy as _copy  # noqa: E402

_BAD_SHAPES = [
    ("langfuse", "langfuse_list_data.json", ("data", 0, "observations", 0, "output", "tool_calls"), -1),
    ("langfuse", "langfuse_list_data.json", ("data",), [None]),
    ("langsmith", "langsmith_tree.json", ("child_runs",), -1),
    ("langsmith", "langsmith_tree.json", ("extra",), 7),
    ("langsmith", "langsmith_tree.json", ("extra", "metadata"), 7),
    ("phoenix", "phoenix_nested.jsonl", (0, "events"), -1),
    ("phoenix", "phoenix_nested.jsonl", (0,), None),
]


def _load_fixture(name):
    text = (FX / name).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except ValueError:
        return [json.loads(ln) for ln in text.splitlines() if ln.strip()]


@pytest.mark.parametrize("source,name,path,value", _BAD_SHAPES)
def test_a_field_of_the_wrong_type_is_not_a_traceback(tmp_path, source, name, path, value):
    doc = _copy.deepcopy(_load_fixture(name))
    node = doc
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    f = tmp_path / "x.json"
    f.write_text(json.dumps(doc), encoding="utf-8")
    try:
        res = trace_import.convert(source, [str(f)])
    except trace_import.TraceImportError:
        return  # a plain refusal is fine
    json.dumps(res.docs)  # or it imported what it could, and the result is still serialisable
