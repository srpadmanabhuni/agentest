"""Pydantic AI offline adapter example covering both an empty tool-call run and a tool-call run."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[2]
PA = ROOT / "examples" / "pydanticai_import"
SAMPLE = PA / "native" / "no_tool_calls.jsonl"
MAP = PA / "import" / "map.json"


def test_pydanticai_no_tool_calls_offline_example(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)

    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    lines = [
        json.loads(line)
        for line in SAMPLE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) == 2

    direct = adapt(lines[0], mapping, base=PA / "import")
    assert direct.tool_calls == []
    assert [m.role for m in direct.messages] == ["user", "assistant"]
    assert "INR 5,000" in direct.messages[1].content

    with_tool = adapt(lines[1], mapping, base=PA / "import")
    assert [(c.name, c.arguments) for c in with_tool.tool_calls] == [
        ("get_policy", {"category": "travel"}),
    ]
    assert with_tool.tool_calls[0].result == '{"travel_limit": 5000}'
    assert with_tool.tool_calls[0].error is False
    assert "INR 5,000" in with_tool.messages[1].content
