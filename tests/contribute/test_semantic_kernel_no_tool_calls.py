"""Import a direct answer and a declared policy lookup from Semantic Kernel history."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt, is_write_from_tools, read_native

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SK = EXAMPLES / "semantic_kernel_import"
TOOLS = EXAMPLES / "langgraph_import" / "agents" / "expense_bot" / "tools.json"


def test_semantic_kernel_no_tool_calls_offline_example(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)

    mapping = json.loads((SK / "import" / "map.json").read_text(encoding="utf-8"))
    is_write = is_write_from_tools(TOOLS)
    direct, lookup = [
        adapt(run, mapping, is_write=is_write, base=SK / "import")
        for run in read_native(SK / "native" / "no_tool_calls.jsonl")
    ]

    assert direct.tool_calls == []
    assert [message.role for message in direct.messages][-2:] == ["user", "assistant"]
    assert direct.messages[-1].content == direct.final_answer == (
        "Yes, a taxi fare for a client visit is usually classified as travel."
    )

    (call,) = lookup.tool_calls
    assert call.name == "get_policy"
    assert call.name in is_write.declared
    assert call.arguments == {"category": "travel"}
    assert call.result == '{"travel_limit": 5000}'
    assert call.side_effect == "read"
    assert call.error is False
    assert lookup.messages[-1].content == lookup.final_answer == (
        "The travel expense limit is INR 5,000."
    )
