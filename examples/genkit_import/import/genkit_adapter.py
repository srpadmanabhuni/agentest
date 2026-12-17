"""Map a recorded Google Genkit trace to an agentest Episode.

Used by ``agentest std import --map examples/genkit_import/import/map.json``: the map selects
``"dialect": "file:genkit_adapter.py"`` and agentest loads this file. Each native record keeps the spans of one Genkit
trace as a list under ``trace``: the values of the ``spans`` map in a Genkit ``TraceData`` object, as the Genkit
trace store and Dev UI save it. This file only maps fields, so it needs no ``genkit`` package, makes no model or network call, and
decides no verdicts.

Written against Genkit 1.45.0 (``genkit`` on npm). Every Genkit action records a span whose ``genkit:*``
attributes hold the action ``genkit:name``, its ``genkit:metadata:subtype`` (``flow``, ``model``, ``tool.v2``,
``util``), a JSON-encoded ``genkit:input`` and ``genkit:output``, and ``genkit:state`` (``success`` or
``error``). A tool span's output is the multipart tool response, ``{"output": ..., "content": [...]}``. The root
span (``genkit:isRoot``) is the flow; its output is the reply.
"""

import json

TOOLS = {"tool", "tool.v2"}


def _json(value):
    """Genkit stores input and output as JSON text; keep the text if it is not JSON."""
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except ValueError:
        return value


def _arguments(value) -> dict:
    """A tool input is any JSON value; keep a scalar or a list under ``value`` instead of dropping it."""
    value = _json(value)
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def _result(attrs: dict, span: dict):
    """The tool's own result is ``output`` in the multipart response; a failed span carries its status message."""
    if attrs.get("genkit:state") == "error":
        status = span.get("status") or {}
        return status.get("message") or _json(attrs.get("genkit:output"))
    out = _json(attrs.get("genkit:output"))
    if isinstance(out, dict) and ("output" in out or "content" in out):
        return out.get("output")
    return out


def _reply(value) -> str:
    """A flow output is usually the reply text; a structured output falls back to its ``text`` or JSON."""
    value = _json(value)
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("text"), str):
        return value["text"]
    return "" if value is None else json.dumps(value)


def to_trace(raw: dict, ep) -> None:
    spans = [s for s in raw.get("trace") or [] if isinstance(s, dict)]
    spans.sort(key=lambda s: (s.get("startTime") or 0, str(s.get("spanId") or "")))
    root = None
    for span in spans:
        attrs = span.get("attributes") or {}
        if attrs.get("genkit:isRoot") is True or attrs.get("genkit:isRoot") == "true":
            root = root or span
        if attrs.get("genkit:metadata:subtype") not in TOOLS:
            continue  # flow, model and util spans are not tool evidence
        ep.add_tool(str(attrs.get("genkit:name") or span.get("displayName") or ""),
                    arguments=_arguments(attrs.get("genkit:input")), result=_result(attrs, span),
                    error=attrs.get("genkit:state") == "error", call_id=str(span.get("spanId") or ""))
    if root is not None:
        text = _reply((root.get("attributes") or {}).get("genkit:output"))
        if text.strip():
            ep.say(text)
