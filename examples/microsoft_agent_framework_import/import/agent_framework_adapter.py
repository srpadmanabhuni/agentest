"""Map a recorded Microsoft Agent Framework run (its list of ``Message`` objects) to an agentest Episode.

Used by ``agentest std import --map examples/microsoft_agent_framework_import/import/map.json``: the map selects
``"dialect": "file:agent_framework_adapter.py"`` and agentest loads this file. Each native record keeps the run's
messages under ``messages``, one ``Message.to_dict()`` per item. This file only maps fields, so it needs no
``agent-framework`` package, makes no model or network call, and decides no verdicts.

Written against Microsoft Agent Framework Python 1.27.0 (``agent_framework.Message`` and the unified
``agent_framework.Content``). A message has a ``role`` (``user``, ``assistant``, ``tool`` or ``system``) and a
``contents`` list. Every content item carries a ``type``:

- ``text``: ``text`` holds the words.
- ``function_call``: ``call_id``, ``name`` and ``arguments`` (a JSON string or an object, passed through as given).
- ``function_result``: ``call_id`` and ``result`` (the tool output serialized to a string). A failed invocation also
  carries ``exception``, which the SDK replaces with the fixed marker ``"FunctionInvocationError"``.

Other content types (reasoning, usage, images, hosted tools) are not read.
"""

import json

from agentest.standards.episode import Message


def _arguments(value) -> dict:
    """``arguments`` may be a JSON string or an object; keep anything else instead of dropping it."""
    if value is None or value == "":
        return {}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {"raw": value}
    return value if isinstance(value, dict) else {"value": value}


def to_trace(raw: dict, ep) -> None:
    calls = {}
    for message in raw.get("messages") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if isinstance(role, dict):  # older previews serialized the role as {"value": "assistant"}
            role = role.get("value")
        contents = [item for item in message.get("contents") or [] if isinstance(item, dict)]
        if role == "assistant" and contents and all(item.get("type") == "function_call" for item in contents):
            ep.say("")  # a tool-call-only assistant message is still a model turn
        for item in contents:
            kind = item.get("type")
            if kind == "text":
                text = str(item.get("text") or "")
                if role == "assistant":
                    if text.strip():
                        ep.say(text)
                elif role == "user" and text != ep.input:  # the run input already opens the first user turn
                    ep.messages.append(Message("user", text))
            elif kind == "function_call" and role == "assistant":
                call_id = str(item.get("call_id") or "")
                call = ep.add_tool(str(item.get("name") or ""), arguments=_arguments(item.get("arguments")), call_id=call_id)
                if call_id:
                    calls[call_id] = call
            elif kind == "function_result":
                call = calls.pop(str(item.get("call_id") or ""), None)
                if call is not None:  # a result without its request has no tool name to attach to
                    exception = item.get("exception")
                    result = item.get("result")
                    call.result = result if result not in (None, "") else exception
                    call.error = bool(exception)
