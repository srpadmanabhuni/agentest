"""BeeAI offline adapter example covering both an empty tool-call run and a tool-call run."""

import json
from pathlib import Path

from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[2]
BA = ROOT / "examples" / "beeai_import"
SAMPLE = BA / "native" / "no_tool_calls.jsonl"
MAP = BA / "import" / "map.json"


def test_beeai_no_tool_calls_offline_example():
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    lines = [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 2

    direct = adapt(lines[0], mapping, base=BA / "import")
    assert direct.tool_calls == []
    assert [m.role for m in direct.messages] == ["user", "assistant"]
    assert "24 and 26 degrees Celsius" in direct.messages[1].content

    with_tool = adapt(lines[1], mapping, base=BA / "import")
    assert [(c.name, c.arguments) for c in with_tool.tool_calls] == [
        ("lookup_tank_schedule", {"tank_id": "TANK-07"}),
    ]
    assert (
        with_tool.tool_calls[0].result
        == '{"tank_id": "TANK-07", "feeding_times": ["09:00", "17:00"]}'
    )
    assert "09:00 and 17:00" in with_tool.messages[1].content
