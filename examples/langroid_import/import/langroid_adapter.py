"""Map a recorded Langroid run (its ``agent.message_history``) to an agentest Episode.

Used by ``agentest std import --map examples/langroid_import/import/map.json``: the map selects
``"dialect": "file:langroid_adapter.py"`` and agentest loads this file. Each native record keeps the agent's history as
``[m.model_dump(mode="json") for m in agent.message_history]``; this file only maps fields, so it needs no
``langroid`` package, makes no model or network call, and decides no verdicts.

Written against Langroid 0.70.7 (``langroid.language_models.base.LLMMessage``): ``role`` is ``system``, ``user``,
``assistant``, ``function`` or ``tool``. With the LLM API's own tools (``use_functions_api=True``, ``use_tools=False``)
an assistant message carries ``tool_calls`` (``{"id", "type": "function", "function": {"name", "arguments"}}``,
arguments already a dict, ``content`` ``None`` when the model returned only calls), and a ``tool`` message carries the
result in ``content`` with the matching ``tool_call_id``. A ``function`` message answers an older single
``function_call`` by ``name``. Langroid's default mode (``use_tools=True``) keeps a tool call as JSON text inside the
assistant ``content``; this adapter does not parse that text.
"""

from agentest.standards.episode import Message


def _arguments(value) -> dict:
    """``arguments`` is a dict (or ``None``); keep a scalar or a list under ``value`` instead of dropping it."""
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def _add(ep, call, pending):
    fn = (call or {}).get("function") if isinstance(call, dict) else None
    if not isinstance(fn, dict):
        return
    added = ep.add_tool(str(fn.get("name") or ""), arguments=_arguments(fn.get("arguments")), call_id=str(call.get("id") or ""))
    pending[added.call_id or "name:" + added.name] = added


def to_trace(raw: dict, ep) -> None:
    pending = {}
    for message in raw.get("trace") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        text = message.get("content")
        text = "" if text is None else str(text)
        if role == "user":
            if text != ep.input:  # the run input already opens the first user turn
                ep.messages.append(Message("user", text))
        elif role == "assistant":
            if text.strip():
                ep.say(text)
            for call in message.get("tool_calls") or []:
                _add(ep, call, pending)
            if isinstance(message.get("function_call"), dict):
                _add(ep, {"function": message["function_call"]}, pending)
        elif role == "tool":
            call = pending.pop(str(message.get("tool_call_id") or ""), None)
            if call is not None:  # a result without its request has no tool name to attach to
                call.result = message.get("content")
        elif role == "function":
            call = pending.pop("name:" + str(message.get("name") or ""), None)
            if call is not None:
                call.result = message.get("content")
        # system messages are instructions, not replies
