"""Map the expense bot's custom events from a single Hexagon run."""

from agentest.standards.importers import NativeLogError


def _call_id(data):
    key = data.get("call_id")
    if not isinstance(key, str) or not key:
        raise NativeLogError("expected a non-empty string for expense call_id")
    return key


def to_trace(raw, ep):
    pending = {}
    seen = set()
    for event in raw["trace"]:
        kind, data = event["type"], event["data"]
        if kind == "expense.reply":
            ep.say(data["text"])
        elif kind == "expense.call":
            key = _call_id(data)
            if key in seen:
                raise NativeLogError("repeated expense call_id")
            seen.add(key)
            pending[key] = ep.add_tool(data["name"], arguments=data["args"], call_id=key)
        elif kind == "expense.result":
            call = pending.pop(_call_id(data), None)
            if call is None:
                raise NativeLogError("expense result without an outstanding call")
            call.result = data["result"]
            call.error = data.get("error", False)
