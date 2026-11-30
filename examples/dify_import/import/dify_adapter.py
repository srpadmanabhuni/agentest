"""Map a recorded Dify OpenTelemetry export to an agentest Episode.

Used by ``agentest std import --map examples/dify_import/import/map.json``: the map selects
``"dialect": "file:dify_adapter.py"`` and agentest loads this file. Each native record keeps one
run's spans under ``trace`` (a list of OTLP spans, or of OTLP ``resourceSpans`` documents). This
file only maps fields, so it needs no Dify package, makes no model or network call, and decides
no verdicts.

Written against the Dify OpenTelemetry provider documented on 30 Nov 2026 (shipped in Dify 1.20.0):
a ``workflow`` or ``message`` root, one span per node named ``<type>_<title>`` (for example
``tool_get_policy``, ``llm_LLM``), ``dify.span.kind`` of ``llm``, ``retriever``, ``tool``,
``agent`` or ``chain``, and ``input.value`` / ``output.value`` as JSON text. The mapper also reads
the internal node-parser attributes ``gen_ai.span.kind`` and ``gen_ai.tool.*`` when they are
present. The examples in this folder are hand-written in that documented shape; they are not an
export from a live Dify run.
"""

from __future__ import annotations

import json
from typing import Any


def _unwrap_otlp(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    if "stringValue" in value:
        return value["stringValue"]
    if "intValue" in value:
        try:
            return int(value["intValue"])
        except (TypeError, ValueError):
            return value["intValue"]
    if "doubleValue" in value:
        return float(value["doubleValue"])
    if "boolValue" in value:
        return bool(value["boolValue"])
    if "arrayValue" in value:
        return [_unwrap_otlp(v) for v in ((value["arrayValue"] or {}).get("values") or [])]
    if "kvlistValue" in value:
        return {str(i.get("key")): _unwrap_otlp(i.get("value"))
                for i in ((value["kvlistValue"] or {}).get("values") or []) if isinstance(i, dict)}
    return value


def _attrs(span: dict) -> dict[str, Any]:
    raw = span.get("attributes")
    if isinstance(raw, dict):
        return {str(k): _unwrap_otlp(v) if isinstance(v, dict) and any(
            x in v for x in ("stringValue", "intValue", "doubleValue", "boolValue", "arrayValue", "kvlistValue")
        ) else v for k, v in raw.items()}
    out: dict[str, Any] = {}
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and item.get("key") is not None:
                out[str(item["key"])] = _unwrap_otlp(item.get("value"))
    return out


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
    if parsed is None or parsed == "":
        return {}
    return {"value": parsed}


def _result(value: Any) -> Any:
    """Keep JSON text as parsed values; unwrap a single documented text/result/output wrapper if that is all it holds."""
    parsed = _jsonish(value)
    if isinstance(parsed, dict) and len(parsed) == 1:
        key, inner = next(iter(parsed.items()))
        if key in {"text", "result", "output", "content"}:
            return inner
    return parsed


def _spans(trace) -> list[dict]:
    found: list[dict] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, list):
            for item in obj:
                walk(item)
            return
        if not isinstance(obj, dict):
            return
        if "resourceSpans" in obj or "scopeSpans" in obj or "spans" in obj:
            for rs in obj.get("resourceSpans") or [obj]:
                if not isinstance(rs, dict):
                    continue
                for scope in rs.get("scopeSpans") or []:
                    if not isinstance(scope, dict):
                        continue
                    for span in scope.get("spans") or []:
                        if isinstance(span, dict):
                            found.append(span)
            if "spans" in obj and not obj.get("resourceSpans") and not obj.get("scopeSpans"):
                for span in obj.get("spans") or []:
                    if isinstance(span, dict):
                        found.append(span)
            return
        if obj.get("name") is not None and ("attributes" in obj or "status" in obj or "traceId" in obj):
            found.append(obj)

    walk(trace)
    return found


def _is_tool(name: str, attrs: dict) -> bool:
    kind = str(attrs.get("dify.span.kind") or attrs.get("gen_ai.span.kind") or "").strip().lower()
    if kind == "tool":
        return True
    if attrs.get("gen_ai.tool.name") or attrs.get("gen_ai.tool.call.arguments") or attrs.get("gen_ai.tool.call.result"):
        return True
    return name.lower().startswith("tool_")


def _tool_name(name: str, attrs: dict) -> str:
    labeled = attrs.get("gen_ai.tool.name")
    if labeled:
        return str(labeled)
    if name.lower().startswith("tool_") and len(name) > 5:
        return name[5:]
    return name


def _errored(span: dict) -> bool:
    status = span.get("status") or {}
    if not isinstance(status, dict):
        return False
    code = status.get("code", status.get("statusCode"))
    return code in (2, "2", "STATUS_CODE_ERROR", "ERROR", "error")


def to_trace(raw: dict, ep) -> None:
    for span in _spans(raw.get("trace") or []):
        name = str(span.get("name") or "")
        attrs = _attrs(span)
        if not _is_tool(name, attrs):
            continue
        args = attrs.get("gen_ai.tool.call.arguments")
        if args in (None, ""):
            args = attrs.get("input.value")
        result = attrs.get("gen_ai.tool.call.result")
        if result in (None, ""):
            result = attrs.get("output.value")
        ep.add_tool(
            _tool_name(name, attrs),
            arguments=_arguments(args),
            result=_result(result) if result not in (None, "") else None,
            error=_errored(span),
            call_id=str(attrs.get("gen_ai.tool.call.id") or attrs.get("dify.node_execution_id") or ""),
        )
    reply = _reply(_spans(raw.get("trace") or []))
    if reply:
        ep.say(reply)


def _reply_text(value) -> str:
    parsed = _result(value)
    if parsed is None:
        return ""
    if isinstance(parsed, dict):
        for key in ("final_answer", "text", "answer", "output", "content"):
            if parsed.get(key) not in (None, ""):
                return str(parsed[key])
        return ""
    return str(parsed).strip()


def _reply(spans: list[dict]) -> str:
    """Assistant text from the end node, else the last LLM node, else the root workflow/message output."""
    scored = []
    for span in spans:
        name = str(span.get("name") or "")
        attrs = _attrs(span)
        kind = str(attrs.get("dify.span.kind") or attrs.get("gen_ai.span.kind") or "").strip().lower()
        text = _reply_text(attrs.get("output.value"))
        if not text:
            continue
        if name.startswith("end_") or name in {"end", "Output"}:
            scored.append((0, text))
        elif kind == "llm" or name.startswith("llm"):
            scored.append((1, text))
        elif name in {"workflow", "message"}:
            scored.append((2, text))
    scored.sort(key=lambda row: row[0])
    return scored[0][1] if scored else ""
