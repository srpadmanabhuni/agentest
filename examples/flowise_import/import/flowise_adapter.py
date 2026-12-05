"""Map a recorded Flowise chat-message export to an agentest Episode.

Used by ``agentest std import --map examples/flowise_import/import/map.json``: the map selects
``"dialect": "file:flowise_adapter.py"`` and agentest loads this file. Each native record keeps one
turn's messages under ``trace`` (the Chat Message API list). This file only maps fields, so it
needs no Flowise package, makes no model or network call, and decides no verdicts.

Written against the Flowise Chat Message API guide, retrieved on 30 Nov 2026: a ``userMessage``
and an ``apiMessage``; the assistant message carries ``usedTools`` entries of
``{"tool", "toolInput", "toolOutput"}``. If ``usedTools`` is empty, the adapter reads
``usedTools`` on each ``agentReasoning`` step instead. The examples in this folder are
hand-written in that documented shape; they are not an export from a live Flowise chatflow.
"""

from __future__ import annotations

import json
from typing import Any

from agentest.standards.episode import Message


def _jsonish(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return value
        try:
            return json.loads(text)
        except ValueError:
            return value
    return value


def _arguments(value: Any) -> dict:
    parsed = _jsonish(value)
    if isinstance(parsed, dict):
        return parsed
    if parsed in (None, ""):
        return {}
    return {"value": parsed}


def _result(value: Any) -> Any:
    parsed = _jsonish(value)
    if isinstance(parsed, dict) and len(parsed) == 1:
        key, inner = next(iter(parsed.items()))
        if key in {"text", "result", "output", "content", "toolOutput"}:
            return inner
    return parsed


def _used_tools(message: dict) -> list[dict]:
    tools = message.get("usedTools") or message.get("used_tools") or []
    if isinstance(tools, list) and tools:
        return [t for t in tools if isinstance(t, dict)]
    found: list[dict] = []
    for step in message.get("agentReasoning") or message.get("agent_reasoning") or []:
        if not isinstance(step, dict):
            continue
        for tool in step.get("usedTools") or step.get("used_tools") or []:
            if isinstance(tool, dict):
                found.append(tool)
    return found


def to_trace(raw: dict, ep) -> None:
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "")
        text = message.get("content")
        if text is None:
            text = message.get("text")
        text = "" if text is None else str(text)
        if role in {"userMessage", "user"} and text and text != ep.input:
            ep.messages.append(Message("user", text))
        for tool in _used_tools(message):
            ep.add_tool(
                str(tool.get("tool") or tool.get("name") or ""),
                arguments=_arguments(tool.get("toolInput", tool.get("tool_input"))),
                result=_result(tool.get("toolOutput", tool.get("tool_output"))),
                error=bool(tool.get("error")),
                call_id=str(tool.get("id") or ""),
            )
        if role in {"apiMessage", "assistant"} and text.strip():
            ep.say(text)
        session = message.get("sessionId") or message.get("session_id")
        if session and not ep.conversation:
            ep.conversation = str(session)
