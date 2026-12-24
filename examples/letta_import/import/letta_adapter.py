"""Map completed Letta API v1 message records to an agentest Episode, offline.

The local mapping accepts tool_call_message and tool_return_message records (current
plural fields and legacy singular fields), and user/assistant text. It does not replay
tools or infer approvals, effects, or results from reasoning or incomplete log entries.
See https://docs.letta.com/api/python/resources/agents/subresources/messages/methods/list.
"""

import json

from agentest.standards.episode import Message


def _entries(message: dict, plural: str, singular: dict | None) -> list:
    entries = message.get(plural)
    if isinstance(entries, list):
        return entries  # prefer the current representation; don't duplicate legacy fields
    return [singular] if isinstance(singular, dict) else []


def _arguments(value) -> dict:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {"raw": value}
    return value if isinstance(value, dict) else ({} if value is None else {"value": value})


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part["text"] for part in content
                       if isinstance(part, dict) and part.get("type") == "text"
                       and isinstance(part.get("text"), str))
    return ""


def to_trace(raw: dict, ep) -> None:
    calls = {}
    first_user = True
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        kind = message.get("message_type")
        if kind == "tool_call_message":
            for item in _entries(message, "tool_calls", message.get("tool_call")):
                if not isinstance(item, dict):
                    continue
                call_id, name = item.get("tool_call_id"), item.get("name")
                if not isinstance(call_id, str) or not call_id or not isinstance(name, str) or not name or call_id in calls:
                    continue
                calls[call_id] = ep.add_tool(name, arguments=_arguments(item.get("arguments")), call_id=call_id)
        elif kind == "tool_return_message":
            for item in _entries(message, "tool_returns", message):
                if not isinstance(item, dict):
                    continue
                call_id = item.get("tool_call_id")
                if item.get("status") not in ("success", "error") or not isinstance(call_id, str):
                    continue
                call = calls.get(call_id)
                if call is None or call.result is not None or call.error:
                    continue
                call.result = item.get("tool_return")
                call.error = item["status"] == "error"
        elif kind == "user_message":
            text = _text(message.get("content"))
            if text.strip():
                if not (first_user and text == ep.input):  # importer inserts the run input
                    ep.messages.append(Message("user", text))
                first_user = False
        elif kind == "assistant_message":
            text = _text(message.get("content"))
            if text.strip():
                ep.say(text)
                ep.final_answer = text
