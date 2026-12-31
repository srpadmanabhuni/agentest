"""Roadmap S1: native span mappings exercise the real offline run CLI."""

import json
from pathlib import Path

from agentest.cli import main

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "otlp"
CURRENT = FIXTURES / "ticket_current.otlp.json"
TOOLS = FIXTURES / "ticket_tools.json"

MAP = {
    "version": "agentest.span-map/1",
    "spans": [
        {"match": {"name": "workflow"}, "operation": "invoke_agent", "attributes": {
            "gen_ai.agent.name": {"source": ["custom.agent"]},
            "gen_ai.input.messages": {"source": ["custom.request", "prompt"], "format": "text"},
            "gen_ai.output.messages": {"source": ["custom.reply"], "format": "text"},
        }},
        {"match": {"prefix": "action:"}, "operation": "execute_tool", "attributes": {
            "gen_ai.tool.name": {"source": ["custom.tool"]},
            "gen_ai.tool.call.id": {"source": ["custom.id"]},
            "gen_ai.tool.call.arguments": {"source": ["custom.call", "args"]},
            "gen_ai.tool.call.result": {"source": ["custom.call", "result"]},
        }},
    ],
}


def _fixture(path):
    current = json.loads(CURRENT.read_text(encoding="utf-8"))
    spans = current["resourceSpans"][0]["scopeSpans"][0]["spans"]
    native = []
    for span in spans:
        attrs = {item["key"]: item["value"]["stringValue"] for item in span["attributes"]}
        if attrs["gen_ai.operation.name"] == "invoke_agent":
            native_attrs = {
                "custom.agent": attrs["gen_ai.agent.name"],
                "custom.request": json.dumps({"prompt": json.loads(attrs["gen_ai.input.messages"])[0]["parts"][0]["content"]}),
                "custom.reply": json.loads(attrs["gen_ai.output.messages"])[0]["parts"][0]["content"],
            }
            name = "workflow"
        elif attrs["gen_ai.operation.name"] == "execute_tool":
            native_attrs = {
                "custom.tool": attrs["gen_ai.tool.name"],
                "custom.id": attrs["gen_ai.tool.call.id"],
                "custom.call": json.dumps({"args": json.loads(attrs["gen_ai.tool.call.arguments"]),
                                           "result": json.loads(attrs["gen_ai.tool.call.result"])}),
            }
            name = f"action:{native_attrs['custom.tool']}"
        else:
            continue  # only the recorded root and real tool calls; no synthetic calls from model messages
        native.append({**span, "name": name, "attributes": [
            {"key": key, "value": {"stringValue": value}} for key, value in native_attrs.items()
        ]})
    current["resourceSpans"][0]["scopeSpans"][0]["spans"] = native
    path.write_text(json.dumps(current), encoding="utf-8")
    return current


def test_native_span_mapping_recovers_retry_and_allowlist_verdicts(tmp_path):
    native, mapping, out = tmp_path / "native.json", tmp_path / "mapping.json", tmp_path / "out.json"
    _fixture(native)
    mapping.write_text(json.dumps(MAP), encoding="utf-8")
    argv = ["std", "run", "--otlp", str(native), "--tools", str(TOOLS),
            "--ids", "T1-006,T5-001", "--json", str(out)]
    assert main(argv) == 0
    unmapped = json.loads(out.read_text())
    assert main(argv + ["--span-map", str(mapping)]) == 0
    mapped = json.loads(out.read_text())["otlp_agent"]
    assert mapped["T1-006"]["status"] == "fail"
    assert mapped["T5-001"]["status"] == "pass"
    assert unmapped["otlp_agent"]["T1-006"]["status"] != "fail"


def test_mapping_applies_to_jsonl_and_protobuf_with_identical_verdicts(tmp_path):
    from agentest.standards.otlp_proto import encode_traces

    native, mapping = tmp_path / "native.json", tmp_path / "map.json"
    doc = _fixture(native)
    mapping.write_text(json.dumps(MAP), encoding="utf-8")
    lines = tmp_path / "native.jsonl"
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    batches = [{"resourceSpans": [{"resource": doc["resourceSpans"][0]["resource"],
                                   "scopeSpans": [{"scope": {}, "spans": [span]}]}]} for span in spans]
    # Collector export order may differ from causal order; one resent span is deduplicated.
    lines.write_text("\n".join(json.dumps(b) for b in list(reversed(batches)) + [batches[1]]), encoding="utf-8")
    proto = tmp_path / "native.pb"
    proto.write_bytes(encode_traces(doc))
    output = tmp_path / "out.json"
    verdicts = []
    for path in (native, lines, proto):
        assert main(["std", "run", "--otlp", str(path), "--span-map", str(mapping), "--tools", str(TOOLS),
                     "--ids", "T1-006,T5-001", "--json", str(output)]) == 0
        verdicts.append(json.loads(output.read_text()))
    assert verdicts[0] == verdicts[1] == verdicts[2]
    assert verdicts[0]["otlp_agent"]["T1-006"]["status"] == "fail"


def test_bad_mapping_fails_without_run_or_output(tmp_path, capsys):
    bad, out = tmp_path / "bad.yml", tmp_path / "output.json"
    bad.write_text("version: agentest.span-map/1\nspans: [nope]\n")
    assert main(["std", "run", "--otlp", str(CURRENT), "--span-map", str(bad), "--json", str(out)]) == 2
    assert not out.exists()
    assert "span" in capsys.readouterr().out


def test_mapping_only_valid_for_native_otlp_run(tmp_path, capsys):
    m = tmp_path / "map.json"
    m.write_text(json.dumps(MAP))
    assert main(["std", "validate", "--span-map", str(m)]) == 2
    assert "only with run --otlp" in capsys.readouterr().out
    assert main(["std", "run", "--span-map", str(m)]) == 2
    assert "only with run --otlp" in capsys.readouterr().out


def test_mapping_is_noop_for_standard_trace_with_unrelated_span_rules(tmp_path):
    m, out = tmp_path / "map.json", tmp_path / "out.json"
    m.write_text(json.dumps(MAP))
    command = ["std", "run", "--otlp", str(CURRENT), "--tools", str(TOOLS), "--json", str(out)]
    assert main(command) == 0
    baseline = json.loads(out.read_text())
    assert main(command + ["--span-map", str(m)]) == 0
    assert json.loads(out.read_text()) == baseline


def test_documented_native_examples_are_conformance_fixtures(tmp_path):
    examples = FIXTURES.parent.parent.parent / "examples" / "span_mapping"
    out = tmp_path / "results.json"
    for filename, expected, code in (("single.otlp.json", "pass", 0), ("duplicate.otlp.json", "fail", 1)):
        assert main(["std", "run", "--otlp", str(examples / filename), "--span-map", str(examples / "mapping.json"),
                     "--tools", str(examples / "tools.json"), "--ids", "T1-006,T5-001", "--strict",
                     "--json", str(out)]) == code
        results = json.loads(out.read_text())["otlp_agent"]
        assert results["T1-006"]["status"] == expected
        assert results["T5-001"]["status"] == "pass"
