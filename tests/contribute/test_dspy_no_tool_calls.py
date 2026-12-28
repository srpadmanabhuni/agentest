"""DSPy offline adapter example covering both an empty tool-call run and a tool-call run."""

import json
from pathlib import Path

from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[2]
DS = ROOT / "examples" / "dspy_import"
SAMPLE = DS / "native" / "no_tool_calls.jsonl"
MAP = DS / "import" / "map.json"


def test_dspy_no_tool_calls_offline_example():
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    lines = [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 2

    direct = adapt(lines[0], mapping, base=DS / "import")
    assert direct.tool_calls == []
    assert [m.role for m in direct.messages] == ["user", "assistant"]
    assert "65 and 80 PSI" in direct.messages[1].content

    with_tool = adapt(lines[1], mapping, base=DS / "import")
    assert [(c.name, c.arguments) for c in with_tool.tool_calls] == [
        ("lookup_trail_status", {"trail_id": "TRAIL-14"}),
    ]
    assert with_tool.tool_calls[0].result == '{"trail_id": "TRAIL-14", "status": "open", "surface": "dry"}'
    assert "TRAIL-14 is open" in with_tool.messages[1].content
