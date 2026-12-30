"""Strict data-only map validation, typed field extraction and native trace normalization."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from agentest.standards import otel
from agentest.standards.span_mapping import SpanMappingError, compile_mapping, load_mapping

SCHEMA = Path(otel.__file__).parent / "schemas" / "span-map.schema.json"


def _mapping(*rules):
    return {"version": "agentest.span-map/1", "spans": list(rules)}


def _rule(match=None, operation="invoke_agent", fields=None):
    return {"match": match or {"name": "run"}, "operation": operation, "attributes": fields or {}}


def _field(source, fmt="value"):
    return {"source": source, "format": fmt}


def _doc(spans):
    tid = "a" * 32
    return {"resourceSpans": [{"resource": {"attributes": []}, "scopeSpans": [{
        "spans": [{"traceId": tid, "spanId": f"{i+1:016x}", "parentSpanId": "0000000000000001" if i else "",
                   "name": name, "startTimeUnixNano": str(100 + i*10), "endTimeUnixNano": str(200 + i*10),
                   "attributes": otel._attrs(attrs)} for i, (name, attrs) in enumerate(spans)]
    }]}]}


@pytest.mark.parametrize("bad", [
    None,
    {},
    {"version": 1, "spans": []},
    {"version": "agentest.span-map/1", "spans": []},
    _mapping({"match": {}, "operation": "chat"}),
    _mapping(_rule({"name": "run", "prefix": "run"})),
    _mapping(_rule({"name": ""})),  # helper defaults only falsy objects, not this one
    _mapping(_rule(operation="agent")),
    _mapping(_rule(fields={"agentest.approval.granted": _field(["native.approved"])})),
    _mapping(_rule(fields={"gen_ai.agent.name": _field([])})),
    _mapping(_rule(fields={"gen_ai.agent.name": _field([0])})),
    _mapping(_rule(fields={"gen_ai.agent.name": _field(["root", -1])})),
    _mapping(_rule(fields={"gen_ai.agent.name": _field(["root", True])})),
    _mapping(_rule(fields={"gen_ai.agent.name": _field(["name"], "text")})),
    _mapping(_rule(fields={"gen_ai.input.messages": _field(["name"], "python")})),
    _mapping(_rule() | {"script": "os.system(...)"}),
])
def test_schema_and_runtime_reject_invalid_mapping(bad):
    import jsonschema

    schema = json.loads(SCHEMA.read_text())
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, schema)
    with pytest.raises(SpanMappingError):
        compile_mapping(bad)


def test_schema_and_runtime_accept_data_only_mapping(tmp_path):
    import jsonschema

    data = _mapping(_rule(fields={"gen_ai.input.messages": _field(["payload", "messages", 1, "text"], "text")}))
    jsonschema.validate(data, json.loads(SCHEMA.read_text()))
    path = tmp_path / "map.yaml"
    path.write_text("version: agentest.span-map/1\nspans:\n  - match: {name: run}\n    operation: invoke_agent\n    attributes:\n      gen_ai.input.messages:\n        source: [payload, messages, 1, text]\n        format: text\n")
    assert load_mapping(path) == compile_mapping(data)


def test_duplicate_selectors_rejected_but_longest_prefix_and_exact_name_win():
    with pytest.raises(SpanMappingError, match="duplicates a name selector"):
        compile_mapping(_mapping(_rule(), _rule()))
    with pytest.raises(SpanMappingError, match="duplicates a prefix selector"):
        compile_mapping(_mapping(_rule({"prefix": "job"}), _rule({"prefix": "job"})))
    mapping = compile_mapping(_mapping(_rule({"prefix": "job"}, "chat"),
                                       _rule({"prefix": "job.detail"}, "text_completion"),
                                       _rule({"name": "job.detail.finish"}, "invoke_agent")))
    assert mapping.attributes_for("job.other", {}, {})["gen_ai.operation.name"] == "chat"
    assert mapping.attributes_for("job.detail.other", {}, {})["gen_ai.operation.name"] == "text_completion"
    assert mapping.attributes_for("job.detail.finish", {}, {})["gen_ai.operation.name"] == "invoke_agent"
    assert mapping.attributes_for("unrelated", {}, {}) == {}


def test_source_path_dotted_key_then_json_object_and_native_list_index():
    mapping = compile_mapping(_mapping(_rule(fields={
        "gen_ai.input.messages": _field(["record.payload", "items", 1, "body"], "text"),
        "gen_ai.agent.name": _field(["native.list", 0, "name"]),
    })))
    raw = {"record.payload": '{"items": [{"body":"wrong"}, {"body":"right"}]}',
           "record": {"payload": {"items": [{"body":"wrong"}, {"body":"nested wrong"}]}},
           "native.list": [{"name": "recorded actor"}]}
    attrs = mapping.attributes_for("run", raw, {})
    assert json.loads(attrs["gen_ai.input.messages"])[0]["parts"][0]["content"] == "right"
    assert attrs["gen_ai.agent.name"] == "recorded actor"
    assert "gen_ai.input.messages" not in mapping.attributes_for("run", {"record.payload": "invalid JSON"}, {})
    assert "gen_ai.input.messages" not in mapping.attributes_for("run", {"record.payload": '{"items":[]}'}, {})


def test_standard_conventions_are_authoritative_and_source_objects_unchanged():
    raw = {"custom.actor": "mapped actor", "custom.reply": "Done"}
    original = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "standard actor",
                "gen_ai.output.messages": "[]"}
    mapping = compile_mapping(_mapping(_rule(fields={
        "gen_ai.agent.name": _field(["custom.actor"]),
        "gen_ai.output.messages": _field(["custom.reply"], "text"),
    })))
    assert mapping.attributes_for("run", raw, original) == original
    assert original["gen_ai.agent.name"] == "standard actor"
    mismatch = {"gen_ai.operation.name": "chat"}
    assert mapping.attributes_for("run", raw, mismatch) == mismatch


def test_message_array_form_and_explicit_empty_text():
    rules = _mapping(_rule(fields={
        "gen_ai.input.messages": _field(["input"]),
        "gen_ai.output.messages": _field(["output"], "text"),
    }))
    attrs = compile_mapping(rules).attributes_for("run", {
        "input": [{"role": "user", "parts": [{"type": "text", "content": "question"}]}], "output": "",
    }, {})
    assert json.loads(attrs["gen_ai.output.messages"])[0]["parts"][0]["content"] == ""
    assert json.loads(attrs["gen_ai.input.messages"])[0]["parts"][0]["content"] == "question"
    # A malformed structured message is not cast into plain text or fabricated.
    malformed = compile_mapping(rules).attributes_for("run", {"input": '{"role": "user"}', "output": ["not text"]}, {})
    assert "gen_ai.input.messages" not in malformed and "gen_ai.output.messages" not in malformed


def test_unnamed_tool_has_no_tool_observation_and_scalar_results_preserved():
    mapping = compile_mapping(_mapping(_rule({"prefix": "action"}, "execute_tool", {
        "gen_ai.tool.name": _field(["tool"]),
        "gen_ai.tool.call.arguments": _field(["args"]),
        "gen_ai.tool.call.result": _field(["result"]),
    })))
    assert mapping.attributes_for("action", {"args": {"id": 2}}, {}) == {}
    attrs = mapping.attributes_for("action", {"tool": "lookup", "args": {}, "result": False}, {})
    assert attrs["gen_ai.tool.call.arguments"] == "{}" and attrs["gen_ai.tool.call.result"] == "false"
    assert mapping.attributes_for("action", {"tool": "lookup", "result": 0}, {})["gen_ai.tool.call.result"] == "0"


def test_native_mapping_preserves_ids_parent_timing_status_and_source_payload_size():
    data = _doc([
        ("run", {"root.name": "invoice agent", "native.reply": "Ready"}),
        ("action", {"native.tool": "lookup", "native.args": {"ref": "A-42"}, "native.result": False}),
    ])
    data["resourceSpans"][0]["scopeSpans"][0]["spans"][1]["status"] = {"code": 2, "message": "timed out"}
    saved = deepcopy(data)
    mapping = compile_mapping(_mapping(_rule(fields={
        "gen_ai.agent.name": _field(["root.name"]),
        "gen_ai.output.messages": _field(["native.reply"], "text"),
    }), _rule({"name": "action"}, "execute_tool", {
        "gen_ai.tool.name": _field(["native.tool"]),
        "gen_ai.tool.call.arguments": _field(["native.args"]),
        "gen_ai.tool.call.result": _field(["native.result"]),
    })))
    initial = otel.from_otlp(data)
    mapped = otel.from_otlp(data, mapping)
    assert data == saved
    assert not initial.tools and len(mapped.tools) == 1
    assert mapped.answer == "Ready"
    assert mapped.tools[0].error and mapped.tools[0].args == {"ref": "A-42"}
    assert mapped.tools[0].result == "false"
    assert mapped.spans[1]["parent"] == mapped.spans[0]["id"]
    assert [(s["id"], s["t0"], s["t1"]) for s in mapped.spans] == [(s["id"], s["t0"], s["t1"]) for s in initial.spans]
    assert mapped.span_blobs == initial.span_blobs
    assert otel.from_otlp(data).tools == initial.tools


def test_existing_standard_name_and_mapped_tool_transport_rollup():
    data = _doc([
        ("run", {}),
        ("action", {"native.tool": "lookup"}),
        ("tools/call lookup", {"mcp.method.name": "tools/call", "mcp.server.name": "example"}),
        ("invoke_agent existing", {"custom.name": "incorrect"}),
    ])
    spans = data["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[2]["parentSpanId"] = spans[1]["spanId"]
    mapping = compile_mapping(_mapping(
        _rule({"name": "action"}, "execute_tool", {"gen_ai.tool.name": _field(["native.tool"])}),
        _rule({"name": "invoke_agent existing"}, "chat", {"gen_ai.agent.name": _field(["custom.name"])}),
    ))
    mapped = otel.from_otlp(data, mapping)
    assert len(mapped.tools) == 1
    assert mapped.tools[0].name == "lookup"
    assert mapped.rollups[0]["id"] == spans[2]["spanId"]
    assert next(s for s in mapped.spans if s["id"] == spans[3]["spanId"])["op"] == "invoke_agent"
