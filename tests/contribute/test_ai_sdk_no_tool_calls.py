"""Import a direct answer and a declared policy lookup from Vercel AI SDK UI messages."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt, is_write_from_tools, read_native

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
AI = EXAMPLES / "ai_sdk_import"
TOOLS = EXAMPLES / "langgraph_import" / "agents" / "expense_bot" / "tools.json"


def test_ai_sdk_no_tool_calls_offline_example(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)

    mapping = json.loads((AI / "import" / "map.json").read_text(encoding="utf-8"))
    is_write = is_write_from_tools(TOOLS)
    direct, lookup = [
        adapt(run, mapping, is_write=is_write, base=AI / "import")
        for run in read_native(AI / "native" / "no_tool_calls.jsonl")
    ]

    assert direct.tool_calls == []
    assert direct.messages[-1].role == "assistant"
    assert direct.messages[-1].content == direct.final_answer == (
        "Yes. Keep the receipt for every taxi fare and attach it when you file the claim."
    )

    (call,) = lookup.tool_calls
    assert call.name == "get_policy"
    assert call.name in is_write.declared
    assert call.arguments == {"category": "travel"}
    assert call.result == {"travel_limit": 5000}
    assert call.call_id == "call_1"
    assert call.side_effect == "read"
    assert call.error is False
    assert lookup.messages[-1].content == lookup.final_answer == (
        "The travel expense limit is INR 5,000."
    )
