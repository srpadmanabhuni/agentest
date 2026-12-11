"""Map a recorded AG-UI event stream to an agentest Episode.

Used by ``agentest std import --map examples/ag_ui_import/import/map.json``: the map selects
``"dialect": "file:ag_ui.py"`` and agentest loads this file. Each native record is one run: the
ordered event list AG-UI streamed for it (``trace``), exactly as CopilotKit's runtime or any
AG-UI-compatible agent emits it. This file only maps fields, so it needs no ``ag_ui`` package,
makes no model or network call, and decides no verdicts.

Written against the AG-UI protocol 1.0 event schema (https://docs.ag-ui.com/concepts/events):
``TEXT_MESSAGE_START {messageId, role}``, ``TEXT_MESSAGE_CONTENT {messageId, delta}``,
``TEXT_MESSAGE_END {messageId}``, ``TOOL_CALL_START {toolCallId, toolCallName, parentMessageId}``,
``TOOL_CALL_ARGS {toolCallId, delta}``, ``TOOL_CALL_END {toolCallId}`` and
``TOOL_CALL_RESULT {messageId, toolCallId, content, role}``. Lifecycle, state, reasoning and
raw/custom events carry no tool or reply evidence for agentest, so they are ignored.
"""

import json

from agentest.standards.episode import Message


def _arguments(text: str) -> dict:
    """TOOL_CALL_ARGS deltas concatenate to a JSON object string; keep a scalar or unparsable value."""
    if not text:
        return {}
    try:
        value = json.loads(text)
    except ValueError:
        return {"raw": text}
    return value if isinstance(value, dict) else {"value": value}


def to_trace(raw: dict, ep) -> None:
    texts: dict = {}   # messageId -> [role, streamed text chunks]
    calls: dict = {}   # toolCallId -> the ToolCall, until its result arrives (start order is kept)
    args: dict = {}    # toolCallId -> streamed argument chunks
    for event in raw.get("trace") or []:
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        mid, cid = event.get("messageId"), event.get("toolCallId")
        if kind == "TEXT_MESSAGE_START":
            texts[mid] = [event.get("role") or "assistant", []]
        elif kind == "TEXT_MESSAGE_CONTENT":
            if mid in texts:
                texts[mid][1].append(str(event.get("delta") or ""))
        elif kind == "TEXT_MESSAGE_END":
            role, chunks = texts.pop(mid, ("assistant", []))
            text = "".join(chunks)
            if role == "user":
                ep.messages.append(Message("user", text))
            elif role == "assistant" and text:
                ep.say(text)
        elif kind == "TOOL_CALL_START":
            calls[cid] = ep.add_tool(str(event.get("toolCallName") or ""), call_id=str(cid))
            args[cid] = []
        elif kind == "TOOL_CALL_ARGS":
            if cid in args:
                args[cid].append(str(event.get("delta") or ""))
        elif kind == "TOOL_CALL_END":
            if cid in calls:
                calls[cid].arguments = _arguments("".join(args.get(cid, [])))
        elif kind == "TOOL_CALL_RESULT":
            call = calls.pop(cid, None)
            if call is not None:
                call.arguments = _arguments("".join(args.pop(cid, [])))
                call.result = event.get("content")
    # a tool call with no result event is still evidence that the agent asked for the tool
    for cid, call in calls.items():
        call.arguments = _arguments("".join(args.get(cid, [])))
