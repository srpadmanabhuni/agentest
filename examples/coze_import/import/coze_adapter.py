"""Map a recorded Coze Chat API v3 run (its message list) to an agentest Episode.

Used by ``agentest std import --map examples/coze_import/import/map.json``: the map selects
``"dialect": "file:coze_adapter.py"`` and agentest loads this file. Each native record keeps the
conversation messages from ``GET /v3/chat/message/list`` (or ``cozepy`` ``chat.messages.list``)
under ``trace``; this file only maps fields, so it needs no ``cozepy`` package, makes no model or
network call, and decides no verdicts.

Written against Coze Chat API v3 (``cozepy`` 0.20.0): a user turn has ``type: "question"``, an
assistant tool call has ``type: "function_call"`` with JSON ``content`` holding ``name`` and
``arguments``, a tool result has ``type: "tool_response"`` (or ``"tool_output"``) with the tool's
output in ``content``, and the final assistant message has ``type: "answer"``. ``follow_up``,
``verbose``, and ``knowledge`` entries are ignored.
"""

import json

from agentest.standards.episode import Message


def _parse_json_dict(value) -> dict | None:
    """Parse a JSON object string or return an existing dict; return None otherwise."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def _arguments(value) -> dict:
    """Coze ``function_call`` arguments are usually a JSON-encoded string; coerce cleanly to a dict."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        if not value.strip():
            return {}
        try:
            parsed = json.loads(value)
        except ValueError:
            return {"raw": value}
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    return {} if value is None else {"value": value}


def to_trace(raw: dict, ep) -> None:
    calls_by_id = {}
    pending = []
    for msg in raw.get("trace") or []:
        if not isinstance(msg, dict):
            continue
        msg_type = msg.get("type")
        role = msg.get("role")
        content = msg.get("content")

        if msg_type == "function_call":
            payload = _parse_json_dict(content)
            if not payload:
                continue
            name = str(payload.get("name") or "").strip()
            if not name:
                continue
            call_id = str(payload.get("call_id") or payload.get("id") or msg.get("call_id") or msg.get("id") or "")
            call = ep.add_tool(name, arguments=_arguments(payload.get("arguments")), call_id=call_id)
            pending.append(call)
            if call_id:
                calls_by_id[call_id] = call
            continue

        if msg_type in ("tool_response", "tool_output"):
            ref_id = str(msg.get("call_id") or msg.get("tool_call_id") or "")
            if not ref_id and (parsed := _parse_json_dict(content)):
                ref_id = str(parsed.get("call_id") or parsed.get("tool_call_id") or "")
            call = calls_by_id.pop(ref_id, None) if ref_id else None
            if call is not None:
                if call in pending:
                    pending.remove(call)
            elif pending:
                call = pending.pop(0)
                if call.call_id:
                    calls_by_id.pop(call.call_id, None)
            else:
                continue
            call.result = content
            call.error = bool(msg.get("is_error") or msg.get("error"))
            continue

        if msg_type == "question" or (not msg_type and role == "user"):
            text = "" if content is None else str(content)
            if text.strip() and text != ep.input:  # the run input already opens the first user turn
                ep.messages.append(Message("user", text))
            continue

        if msg_type == "answer" or (not msg_type and role == "assistant"):
            text = "" if content is None else str(content)
            if text.strip():
                ep.say(text)
