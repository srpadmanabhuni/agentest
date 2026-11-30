"""Map a recorded Strands Agents run (its ``agent.messages``) to an agentest Episode.

Used by ``agentest std import --map examples/strands_import/import/map.json``: the map selects
``"dialect": "file:strands_adapter.py"`` and agentest loads this file. Each native record keeps the agent's message
list as ``agent.messages``; this file only maps fields, so it needs no ``strands`` package, makes no model or
network call, and decides no verdicts.

Written against Strands Agents 1.68.0 (``strands.types.content.Message``): ``role`` is ``user`` or ``assistant`` and
``content`` is a list of blocks. An assistant ``toolUse`` block carries ``name``, ``toolUseId`` and ``input``. The
result comes back in a later *user* message as a ``toolResult`` block with the same ``toolUseId``, a ``status`` of
``success`` or ``error`` and a ``content`` list of ``{"text": ...}`` or ``{"json": ...}`` items. Other block types
(reasoning, images, documents) are not read.
"""

from agentest.standards.episode import Message


def _arguments(value) -> dict:
    """``toolUse.input`` is any JSON value; keep a scalar or a list under ``value`` instead of dropping it."""
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def _result(content):
    """One content item gives its text or JSON; several give a list, so no item is lost."""
    parts = [b["text"] if "text" in b else b["json"] for b in content or [] if isinstance(b, dict) and ("text" in b or "json" in b)]
    return parts[0] if len(parts) == 1 else (parts or None)


def to_trace(raw: dict, ep) -> None:
    calls = {}
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        for block in message.get("content") or []:
            if not isinstance(block, dict):
                continue
            if "text" in block:
                text = str(block["text"])
                if role == "assistant":
                    if text.strip():
                        ep.say(text)
                elif text != ep.input:  # the run input already opens the first user turn
                    ep.messages.append(Message("user", text))
            elif "toolUse" in block and role == "assistant":
                use = block["toolUse"] or {}
                call_id = str(use.get("toolUseId") or "")
                call = ep.add_tool(str(use.get("name") or ""), arguments=_arguments(use.get("input")), call_id=call_id)
                if call_id:
                    calls[call_id] = call
            elif "toolResult" in block:
                found = block["toolResult"] or {}
                call = calls.pop(str(found.get("toolUseId") or ""), None)
                if call is not None:  # a result without its request has no tool name to attach to
                    call.result = _result(found.get("content"))
                    call.error = found.get("status") == "error"
