"""Offline Agno example covering direct answers and declared tool calls."""

import json
from pathlib import Path

from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[2]
AGNO = ROOT / "examples" / "agno_import"
NATIVE = AGNO / "native" / "no_tool_calls.jsonl"
MAP = AGNO / "import" / "map.json"
TOOLS = AGNO / "agents" / "library_assistant" / "tools.json"


def test_agno_import_preserves_direct_answer_and_declared_tool_call() -> None:
    rows = [json.loads(line) for line in NATIVE.read_text(encoding="utf-8").splitlines() if line.strip()]
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    declared_tools = json.loads(TOOLS.read_text(encoding="utf-8"))
    declared_names = {tool["name"] for tool in declared_tools["tools"]}

    assert len(rows) == 2
    assert len({row["run_id"] for row in rows}) == 2

    direct_answer, tool_run = [adapt(row, mapping, base=AGNO / "import") for row in rows]

    assert direct_answer.tool_calls == []
    assert direct_answer.messages[-1].content == ("The central library closes at 8:00 PM on weekdays.")

    assert len(tool_run.tool_calls) == 1
    call = tool_run.tool_calls[0]
    assert call.name in declared_names
    assert call.name == "lookup_library_hours"
    assert call.arguments == {"branch": "science-wing", "day": "weekday"}
    assert call.result == "The science wing closes at 8:00 PM on weekdays."
    assert call.error is False
