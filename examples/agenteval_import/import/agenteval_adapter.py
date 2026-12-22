"""Offline adapter for a single AgentEval GET /traces/{trace_id} response."""

import argparse
import json
import re
from pathlib import Path

from agentest.standards import importers

HERE = Path(__file__).resolve().parent


def tool_events(raw):
    if not isinstance(raw, dict) or raw.get("partial") is not False:
        raise importers.NativeLogError("AgentEval requires a complete trace (partial must be false)")
    events = raw.get("events")
    if not isinstance(events, list):
        raise importers.NativeLogError("expected AgentEval events")
    if not isinstance(raw.get("trace_id"), str) or not raw.get("root_span_id") or not isinstance(raw.get("attempt"), dict):
        raise importers.NativeLogError("expected trace_id, root_span_id and attempt")
    if not all(isinstance(event, dict) and event.get("kind") for event in events):
        raise importers.NativeLogError("expected an event kind for each event")
    calls = [event for event in events if event["kind"] == "tool_call"]
    if not re.fullmatch(r"[0-9a-f]{32}", raw["trace_id"]) or not int(raw["trace_id"], 16):
        raise importers.NativeLogError("invalid OTLP trace_id")
    seen = set()
    for span_id in [raw["root_span_id"], *(e.get("span_id") for e in calls)]:
        if not isinstance(span_id, str) or not re.fullmatch(r"[0-9a-f]{16}", span_id) or not int(span_id, 16) or span_id in seen:
            raise importers.NativeLogError("expected unique, nonzero OTLP span IDs")
        seen.add(span_id)
    for event in calls:
        if not event.get("name") or not isinstance(event.get("seq"), int):
            raise importers.NativeLogError("expected name and integer seq on tool_call")
        if event.get("parent_span_id") != raw["root_span_id"]:
            raise importers.NativeLogError("expected tool calls directly under the attempt span")
    return sorted(calls, key=lambda event: event["seq"])


WITHHELD = re.compile(r"\[REDACTED\]|\[depth limit\]|\[truncated |\[\d+ more (items|keys)\]")


def validate_allowlist(raw):
    configuration = raw.get("configuration")
    config = configuration.get("config") if isinstance(configuration, dict) else None
    names = config.get("tools") if isinstance(config, dict) else None
    if not isinstance(names, list) or not all(isinstance(name, str) and name.strip() for name in names):
        raise importers.NativeLogError("expected configuration.config.tools as a list of tool names")
    if any(WITHHELD.search(name) for name in names):
        raise importers.NativeLogError("cannot evaluate a redacted or truncated tool allowlist")


def metadata(event):
    value = event.get("metadata")
    return value if isinstance(value, dict) else {}


def to_trace(raw, ep):
    """Entry point for agentest std import --map."""
    calls = tool_events(raw)
    validate_allowlist(raw)
    ep.probe = raw["trace_id"]
    task = raw.get("task")
    if isinstance(task, dict):
        ep.input = task.get("prompt") or ""
    ep.error = raw["attempt"].get("error_code")
    for event in calls:
        meta = metadata(event)
        args = meta.get("arguments")
        if not isinstance(args, dict) or WITHHELD.search(json.dumps(args)):
            args = None
        failed = meta.get("error") == "tool_not_allowed" or meta.get("ok") is False or event.get("status") == "error"
        ep.add_tool(event["name"], arguments=args, error=failed, call_id=event["span_id"])


def restore_source_fields(raw, doc):
    """Restore fields normalized by std import, matching calls by source span ID."""
    events = {e["span_id"]: e for e in raw["events"] if e["kind"] == "tool_call"}
    root, *spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root.update(traceId=raw["trace_id"], spanId=raw["root_span_id"])
    for span in spans:
        attrs = {item["key"]: item for item in span["attributes"]}
        call_id = attrs["gen_ai.tool.call.id"]["value"]["stringValue"]
        event = events[call_id]
        span.update(traceId=raw["trace_id"], spanId=call_id, parentSpanId=event["parent_span_id"])
        meta = metadata(event)
        # The serializer defaults missing arguments to {}. Keep a real empty object.
        args = attrs.get("gen_ai.tool.call.arguments")
        if args and meta.get("arguments") != {} and args["value"]["stringValue"] == "{}":
            span["attributes"].remove(args)
        if meta.get("error") == "tool_not_allowed":
            attrs["error.type"]["value"] = {"stringValue": "guard_denied"}


def convert(raw):
    """Import one attempt, preserve its source evidence and export declared tools."""
    mapping = json.loads((HERE / "map.json").read_text(encoding="utf-8"))
    doc, = importers.to_docs([raw], mapping, "agenteval", base=HERE)
    restore_source_fields(raw, doc)
    return doc, {"tools": [{"name": name} for name in raw["configuration"]["config"]["tools"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="output directory for one attempt")
    args = parser.parse_args()
    try:
        doc, tools = convert(json.loads(args.trace.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(f"cannot import AgentEval trace: {exc}")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, value in (("trace.otlp.json", doc), ("tools.json", tools)):
        (args.out / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
