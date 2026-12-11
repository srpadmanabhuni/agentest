"""Map a recorded Langflow flow run (its ``Message`` objects) to an agentest Episode.

Used by ``agentest std import --map examples/langflow_import/import/map.json``: the map selects
``"dialect": "file:langflow_adapter.py"`` and agentest loads this file. Each native record keeps the run's
messages as stored Langflow ``Message`` dicts (see ``GET /api/v1/monitor/messages``); this file only maps
fields, so it needs no ``langflow`` package, makes no model or network call, and decides no verdicts.

Written against Langflow 1.14.0 (``lfx.schema.message.Message``): ``sender`` is ``User`` or ``Language
Model``; a run's text lives in ``data.text`` and, for the agent, in ``content_blocks`` — tool calls are
``tool_use`` blocks (``{"type": "tool_use", "id", "name", "tool_input", "output", "error"}``) and the final
reply is a ``text`` block, in order, tool calls first and final text last. Text-only messages keep
``content_blocks`` empty. A ``tool_use`` block carries its own result, so no separate tool message is needed.
"""

from agentest.standards.episode import Message


def _text(data) -> str:
    """Message text lives in ``data.text``; fall back to a top-level ``text`` if present."""
    if isinstance(data, dict):
        return str(data.get("text") or "")
    return "" if data is None else str(data)


def to_trace(raw: dict, ep) -> None:
    calls = {}
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        sender = message.get("sender")
        blocks = message.get("content_blocks") or []
        if sender == "User":
            text = _text(message.get("data")) or str(message.get("text") or "")
            if text and text != ep.input:  # the run input already opens the first user turn
                ep.messages.append(Message("user", text))
            continue
        if sender != "Language Model":
            continue  # system messages are instructions, not replies
        actor = str(message.get("sender_name") or "")
        if blocks:
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    call_id = str(block.get("id") or "")
                    call = ep.add_tool(str(block.get("name") or ""),
                                       arguments=block.get("tool_input") or {},
                                       result=block.get("output"),
                                       error=bool(block.get("error")),
                                       actor=actor, call_id=call_id)
                    if call_id:
                        calls[call_id] = call
                elif block.get("type") == "text" and str(block.get("text") or "").strip():
                    ep.say(str(block["text"]), actor=actor)
        elif _text(message.get("data")).strip():  # text-only agent message: no content blocks
            ep.say(_text(message.get("data")), actor=actor)
