"""Map a recorded BeeAI Framework run (its memory messages) to an agentest Episode.

Used by ``agentest std import --map examples/beeai_import/import/map.json``: the map selects
``"dialect": "file:beeai_adapter.py"`` and agentest loads this file. Each native record keeps the run's memory as a
list of ``Message.to_plain()`` dicts under ``trace``; this file only maps fields, so it needs no
``beeai_framework`` package, makes no model or network call, and decides no verdicts.

Written against BeeAI Framework 0.1.87 (``beeai-framework`` on PyPI, ``beeai_framework.backend.message``). A message
has a ``role`` (``user``, ``assistant``, ``tool``, ``system``) and a ``content`` list. An assistant ``tool-call``
item carries ``id``, ``tool_name`` and ``args`` (a JSON string). The result comes back in a ``tool`` message as a
``tool-result`` item with the same ``tool_call_id``. The ``RequirementAgent`` answers through its ``final_answer``
tool (``{"response": ...}``), and writes a failed tool's result as its tool-error prompt, which opens with
``The tool has failed;``.
"""

import json

from agentest.standards.episode import Message

FINAL = "final_answer"
FAILED = "The tool has failed;"


def _arguments(value) -> dict:
    """``args`` is JSON text; keep a scalar or a list under ``value`` instead of dropping it."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else None
        except ValueError:
            pass
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def to_trace(raw: dict, ep) -> None:
    calls, finals = {}, set()
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        for item in message.get("content") or []:
            if not isinstance(item, dict):
                continue
            kind = item.get("type")
            if kind == "text":
                text = str(item.get("text", ""))
                if role == "assistant":
                    if text.strip():
                        ep.say(text)
                elif role == "user" and text != ep.input:  # the run input already opens the first user turn
                    ep.messages.append(Message("user", text))
            elif kind == "tool-call" and role == "assistant":
                call_id, args = str(item.get("id") or ""), _arguments(item.get("args"))
                if item.get("tool_name") == FINAL:
                    finals.add(call_id)
                    reply = str(args.get("response", args.get("value", "")))
                    if reply.strip():
                        ep.say(reply)
                    continue
                call = ep.add_tool(str(item.get("tool_name") or ""), arguments=args, call_id=call_id)
                if call_id:
                    calls[call_id] = call
            elif kind == "tool-result":
                call_id = str(item.get("tool_call_id") or "")
                call = calls.pop(call_id, None)
                if call is not None:  # the final answer's echo and a result without its request are not tool evidence
                    result = item.get("result")
                    call.result = result
                    call.error = isinstance(result, str) and result.startswith(FAILED)
