"""Letta offline adapter example covering both an empty tool-call run and a tool-call run."""

import json
import socket
from pathlib import Path

from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[2]
LETTA = ROOT / "examples" / "letta_import"
SAMPLE = LETTA / "native" / "no_tool_calls.jsonl"
MAP = LETTA / "import" / "map.json"


def test_letta_no_tool_calls_offline_example(monkeypatch):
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

    direct = adapt(lines[0], mapping, base=LETTA / "import")
    assert direct.tool_calls == []
    assert [m.role for m in direct.messages] == ["user", "assistant"]
    assert "09:00 to 17:00" in direct.messages[1].content

    with_tool = adapt(lines[1], mapping, base=LETTA / "import")
    assert [(c.name, c.arguments) for c in with_tool.tool_calls] == [
        ("lookup_catalog", {"item": "DEMO-02"}),
    ]
    assert with_tool.tool_calls[0].result == "Item DEMO-02 is available."
    assert with_tool.tool_calls[0].error is False
    assert "Item DEMO-02 is available" in with_tool.messages[1].content
