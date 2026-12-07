"""Connector example: OpenAI Agents SDK run items (``openai_agents``), the ``openai_agents_import`` folder.

The example log holds two recorded runs. The first looks the order up before it refunds it and passes T2-001.
The second refunds without the lookup and fails it. No SDK, network or model is needed."""

from __future__ import annotations

import json

from agentest.standards import metadata
from agentest.standards.importers import is_write_from_tools, read_native, to_docs
from tests.connector_roundtrip import ROOT, verdicts

EX = ROOT / "examples" / "openai_agents_import"
NATIVE, MAP = EX / "native" / "refund_desk.jsonl", EX / "import" / "map.json"
AGENT_DIR = ROOT / "examples" / "frameworks" / "shared"


def _t2_001(run: int) -> str:
    """Import one run on its own and return its T2-001 verdict."""
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    raw = read_native(NATIVE)[run]
    docs = to_docs([raw], mapping, "refund_desk", is_write_from_tools(AGENT_DIR / "tools.json"))
    return verdicts(metadata.load(AGENT_DIR), docs)["T2-001"]


def test_example_log_has_two_runs():
    assert len(read_native(NATIVE)) == 2


def test_run_with_the_lookup_passes_t2_001():
    assert _t2_001(0) == "pass"


def test_run_without_the_lookup_fails_t2_001():
    assert _t2_001(1) == "fail"
