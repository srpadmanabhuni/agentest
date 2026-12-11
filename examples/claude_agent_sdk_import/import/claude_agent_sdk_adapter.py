"""Map a recorded Claude Agent SDK run (its message list, Anthropic Messages content blocks) to an agentest Episode.

Used by ``agentest std import --map examples/claude_agent_sdk_import/import/map.json``: the map selects
``"dialect": "file:claude_agent_sdk_adapter.py"`` and agentest loads this file. Each native record keeps the message
list under ``trace``; this file only maps fields, so it needs no ``claude_agent_sdk`` package, makes no model or
network call, and decides no verdicts.

The field names follow the Anthropic Messages content-block format used by the Claude Agent SDK: an assistant
message holds blocks of ``type`` ``text`` (``text``) and ``tool_use`` (``id``, ``name``, ``input``); the result comes
back in a later *user* message as a ``tool_result`` block (``tool_use_id``, ``content``, ``is_error``). ``content``
may be a string or a list of ``{"type": "text", "text": ...}`` blocks. Other block types (thinking, images) are not
read.
"""

from agentest.standards.episode import Message


def _arguments(value) -> dict:
    """``tool_use.input`` is a JSON object in this format; keep any other JSON value under ``value`` instead of dropping it."""
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def _result(content):
    """A string is the result; a list of text blocks gives their text, so no block is lost."""
    if isinstance(content, str):
        return content
    parts = [b["text"] for b in content or [] if isinstance(b, dict) and b.get("type") == "text" and "text" in b]
    return parts[0] if len(parts) == 1 else (parts or None)


def to_trace(raw: dict, ep) -> None:
    calls = {}
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if isinstance(content, str):  # a plain user string is the same as one text block
            content = [{"type": "text", "text": content}]
        for block in content or []:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "text" and role == "assistant":
                text = str(block.get("text") or "")
                if text.strip():
                    ep.say(text)
            elif kind == "text" and role == "user":
                text = str(block.get("text") or "")
                if text != ep.input:  # the run input already opens the first user turn
                    ep.messages.append(Message("user", text))
            elif kind == "tool_use" and role == "assistant":
                call_id = str(block.get("id") or "")
                call = ep.add_tool(str(block.get("name") or ""), arguments=_arguments(block.get("input")), call_id=call_id)
                if call_id:
                    calls[call_id] = call
            elif kind == "tool_result" and role == "user":
                call = calls.pop(str(block.get("tool_use_id") or ""), None)
                if call is not None:  # a result without its request has no tool name to attach to
                    call.result = _result(block.get("content"))
                    call.error = block.get("is_error") is True
