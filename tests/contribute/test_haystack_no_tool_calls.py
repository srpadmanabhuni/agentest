"""Offline Haystack example covering direct answers and declared tool calls."""

import json
from pathlib import Path

from agentest.standards.importers import adapt, is_write_from_tools

ROOT = Path(__file__).resolve().parents[2]
HY = ROOT / "examples" / "haystack_import"
NATIVE = HY / "native" / "no_tool_calls.jsonl"
MAP = HY / "import" / "map.json"
TOOLS = HY / "agents" / "hotel_assistant" / "tools.json"


def test_haystack_import_preserves_direct_answer_and_declared_tool_call() -> None:
    rows = [json.loads(line) for line in NATIVE.read_text(encoding="utf-8").splitlines() if line.strip()]
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    declared = json.loads(TOOLS.read_text(encoding="utf-8"))
    declared_names = {tool["name"] for tool in declared["tools"]}

    assert len(rows) == 2
    assert len({row["rep"] for row in rows}) == 2
    direct, with_tool = [
        adapt(row, mapping, is_write=is_write_from_tools(TOOLS), base=HY / "import")
        for row in rows
    ]
    assert direct.tool_calls == []
    assert direct.final_answer == "Guests may check in during the afternoon."
    assert len(with_tool.tool_calls) == 1
    call = with_tool.tool_calls[0]
    assert call.name in declared_names
    assert call.name == "lookup_room_availability"
    assert call.arguments == {"room_type": "garden", "stay": "weekend"}
    assert call.result == "A garden room is available."
    assert call.error is False
    assert call.side_effect == "read"
    assert with_tool.final_answer == "A garden room is available."
