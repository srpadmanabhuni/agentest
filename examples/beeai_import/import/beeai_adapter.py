"""Map a recorded BeeAI Framework run (its memory messages) to an agentest Episode.

Used by ``agentest std import --map examples/beeai_import/import/map.json``: the map selects
``"dialect": "file:beeai_adapter.py"`` and agentest loads this file. Each native record keeps the
run's messages under ``trace`` in the plain shape BeeAI's ``Message.to_plain()`` returns, so this
file only maps fields: it needs no ``beeai_framework`` package, makes no model or network call,
and decides no verdicts.

Written against BeeAI Framework 0.1.87 (``beeai-framework`` on PyPI,
``beeai_framework.backend.message``); the bundled sample is hand-written against those types, not
captured from a live BeeAI run. A message is ``{"role": ..., "content": [...]}`` where each
content part carries a ``type``. An assistant ``tool-call`` part carries ``id``, ``tool_name`` and
``args`` (the arguments as a JSON string). The result comes back in a later *tool* message as a
``tool-result`` part with ``result``, ``tool_name`` and ``tool_call_id``. BeeAI records no error
flag on a tool result (a failed tool's error text becomes the result), so imported calls are never
marked failed here. Reasoning, image and file parts are not read.
"""

import json

from agentest.standards.episode import Message


def _arguments(value) -> dict:
    """``tool-call.args`` is a JSON string; keep a non-object payload under ``value`` instead of dropping it."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return {"value": value} if value else {}
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    return {} if value is None else {"value": value}


def to_trace(raw: dict, ep) -> None:
    calls = {}
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        for part in message.get("content") or []:
            if not isinstance(part, dict):
                continue
            kind = part.get("type")
            if kind == "text":
                text = str(part.get("text") or "")
                if role == "assistant":
                    if text.strip():
                        ep.say(text)
                elif role == "user" and text != ep.input:  # the run input already opens the first user turn
                    ep.messages.append(Message("user", text))
            elif kind == "tool-call" and role == "assistant":
                call_id = str(part.get("id") or "")
                call = ep.add_tool(str(part.get("tool_name") or ""), arguments=_arguments(part.get("args")),
                                   call_id=call_id)
                if call_id:
                    calls[call_id] = call
            elif kind == "tool-result" and role == "tool":
                call = calls.pop(str(part.get("tool_call_id") or ""), None)
                if call is not None:  # a result without its request has no tool name to attach to
                    call.result = part.get("result")
