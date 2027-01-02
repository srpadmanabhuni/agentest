"""Import a direct answer and a declared order lookup from AutoGen AgentChat records."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt, is_write_from_tools, read_native

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
AUTOGEN = EXAMPLES / "autogen_import"
TOOLS = AUTOGEN / "agent" / "tools.json"


def test_autogen_no_tool_calls_offline_example(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)

    mapping = json.loads((AUTOGEN / "import" / "map.json").read_text(encoding="utf-8"))
    is_write = is_write_from_tools(TOOLS)
    direct, lookup = [
        adapt(run, mapping, is_write=is_write, base=AUTOGEN / "import")
        for run in read_native(AUTOGEN / "native" / "no_tool_calls.jsonl")
    ]

    assert direct.tool_calls == []
    assert direct.messages[-1].role == "assistant"
    assert direct.messages[-1].content == direct.final_answer == (
        "A card refund usually reaches your statement in 3-5 working days."
    )

    (call,) = lookup.tool_calls
    assert call.name == "lookup_order"
    assert call.name in is_write.declared
    assert call.arguments == {"order_id": "ORD-9"}
    assert call.result == '{"total": 40}'
    assert call.side_effect == "read"
    assert call.error is False
    assert lookup.messages[-1].content == lookup.final_answer == (
        "Order ORD-9 totals INR 40, so it can be refunded in full."
    )
