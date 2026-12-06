"""Microsoft Agent Framework OTel example gives the same verdicts as the LangGraph expense-bot log."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.otel import from_otlp

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
MAF = ROOT / "examples" / "microsoft_agent_framework_import"
CARD = LG / "agents" / "expense_bot" / "agent-card.json"
TOOLS = LG / "agents" / "expense_bot" / "tools.json"
TRACE = MAF / "native" / "expense_bot.otlp.jsonl"
LG_TRACE = LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS),
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_maf_example_matches_langgraph_verdicts(tmp_path):
    got = _verdicts(TRACE, tmp_path / "maf.json")
    want = _verdicts(LG_TRACE, tmp_path / "lg.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_uses_documented_span_names():
    """Root invoke_agent, chat <model>, and execute_tool spans with GenAI tool attributes."""
    docs = [json.loads(x) for x in TRACE.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(docs) == 4
    names = []
    for doc in docs:
        for scope in doc["resourceSpans"][0]["scopeSpans"]:
            for span in scope["spans"]:
                names.append(span["name"])
    assert any(n.startswith("invoke_agent ") for n in names)
    assert any(n.startswith("chat ") for n in names)
    assert any(n.startswith("execute_tool ") for n in names)
    run = from_otlp(docs[0])
    assert run.tools and all(t.name and t.args is not None for t in run.tools)
