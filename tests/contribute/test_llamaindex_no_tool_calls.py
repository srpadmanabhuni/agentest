"""LlamaIndex offline adapter example covering direct answers and tool calls."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt, read_native

ROOT = Path(__file__).resolve().parents[2]
LLAMAINDEX = ROOT / "examples" / "llamaindex_import"
SAMPLE = LLAMAINDEX / "native" / "no_tool_calls.jsonl"
MAP = LLAMAINDEX / "import" / "map.json"


def test_llamaindex_no_tool_calls_offline_example(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)

    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    direct, lookup = [
        adapt(run, mapping, base=LLAMAINDEX / "import")
        for run in read_native(SAMPLE)
    ]

    assert direct.tool_calls == []
    assert [message.role for message in direct.messages] == ["user", "assistant"]
    assert direct.messages[-1].content == direct.final_answer == "The tip was INR 50."

    (call,) = lookup.tool_calls
    assert call.name == "get_policy"
    assert call.arguments == {"category": "travel"}
    assert call.result == '{"travel_limit": 5000}'
    assert call.error is False
    assert lookup.messages[-1].content == lookup.final_answer == (
        "The travel expense limit is INR 5,000."
    )
