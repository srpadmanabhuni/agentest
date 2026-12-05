"""Map a recorded Langflow traces Download JSON (or /monitor/traces body) to an agentest Episode.

Used by ``agentest std import --map examples/langflow_import/import/map.json``: the map selects
``"dialect": "file:langflow_adapter.py"`` and agentest loads this file. Each native record keeps
one flow run under ``trace`` (a list whose item is a TraceRead object, or a flat list of spans).
This file only maps fields, so it needs no Langflow package, makes no model or network call, and
decides no verdicts.

Written against the Langflow Traces guide and the TraceRead / SpanReadResponse contract,
retrieved on 30 Nov 2026: camelCase JSON, each span has ``name``, ``type`` (``chain``, ``llm``,
``tool``, ``retriever``, ``embedding``, ``parser``, or ``agent``), ``inputs``, ``outputs``,
``status``, ``error``, and nested ``children``. A tool span is ``type: tool`` (the name often
follows ``tool <name>``). The examples in this folder are hand-written in that documented
shape; they are not an export from a live Langflow run.
"""

from __future__ import annotations

import json
from typing import Any


def _jsonish(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return value
        try:
            return json.loads(text)
        except ValueError:
            return value
    return value


def _arguments(value: Any) -> dict:
    parsed = _jsonish(value)
    if isinstance(parsed, dict):
        return parsed
    if parsed in (None, ""):
        return {}
    return {"value": parsed}


def _result(value: Any) -> Any:
    parsed = _jsonish(value)
    if isinstance(parsed, dict) and len(parsed) == 1:
        key, inner = next(iter(parsed.items()))
        if key in {"text", "result", "output", "content", "message"}:
            return inner
    return parsed


def _text(value: Any) -> str:
    parsed = _result(value)
    if parsed is None:
        return ""
    if isinstance(parsed, dict):
        for key in ("final_answer", "text", "answer", "output", "content", "message"):
            if parsed.get(key) not in (None, ""):
                return str(parsed[key])
        return ""
    return str(parsed).strip()


def _spans(items) -> list[dict]:
    found: list[dict] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, list):
            for item in obj:
                walk(item)
            return
        if not isinstance(obj, dict):
            return
        if obj.get("spans") is not None or obj.get("traces") is not None:
            for span in obj.get("spans") or []:
                walk(span)
            for tr in obj.get("traces") or []:
                walk(tr)
            return
        if obj.get("name") is not None and (obj.get("type") is not None or "inputs" in obj or "outputs" in obj):
            found.append(obj)
            walk(obj.get("children") or [])

    walk(items)
    return found


def _tool_name(span: dict) -> str:
    labeled = (span.get("attributes") or {}).get("gen_ai.tool.name") if isinstance(span.get("attributes"), dict) else None
    if labeled:
        return str(labeled)
    name = str(span.get("name") or "")
    if name.lower().startswith("tool ") and len(name) > 5:
        return name[5:]
    return name


def _is_tool(span: dict) -> bool:
    kind = str(span.get("type") or span.get("span_type") or "").strip().lower()
    if kind == "tool":
        return True
    name = str(span.get("name") or "")
    return name.lower().startswith("tool ")


def _errored(span: dict) -> bool:
    status = str(span.get("status") or "").strip().lower()
    if status == "error":
        return True
    return bool(span.get("error"))


def _trace_payload(raw: dict) -> Any:
    trace = raw.get("trace") or []
    if isinstance(trace, list) and len(trace) == 1 and isinstance(trace[0], dict) and (
        "spans" in trace[0] or "sessionId" in trace[0] or "session_id" in trace[0] or "flowId" in trace[0]
    ):
        return trace[0]
    return trace


def to_trace(raw: dict, ep) -> None:
    payload = _trace_payload(raw)
    if isinstance(payload, dict):
        session = payload.get("sessionId") or payload.get("session_id")
        if session and not ep.conversation:
            ep.conversation = str(session)
        reply = _text(payload.get("output"))
    else:
        reply = ""
    for span in _spans(payload if not isinstance(payload, dict) else [payload]):
        if not _is_tool(span):
            if not reply:
                kind = str(span.get("type") or "").strip().lower()
                if kind in {"agent", "chain", "llm"}:
                    reply = _text(span.get("outputs") or span.get("output"))
            continue
        ep.add_tool(
            _tool_name(span),
            arguments=_arguments(span.get("inputs") if span.get("inputs") is not None else span.get("input")),
            result=_result(span.get("outputs") if span.get("outputs") is not None else span.get("output")),
            error=_errored(span),
            call_id=str(span.get("id") or ""),
        )
    if reply:
        ep.say(reply)
