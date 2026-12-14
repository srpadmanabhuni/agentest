"""CrewAI live crew (examples/crewai_live): the bridge's spans are judged by agentest.

CI replays the event logs recorded from live runs of the crew through the same bridge code, so it needs neither CrewAI
nor a model. With CrewAI installed, the last test runs the crew itself (offline, scripted model steps).
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "crewai_live"
CARD, TOOLS = EX / "agent" / "agent-card.json", EX / "agent" / "tools.json"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"crewai_live_{name}", EX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


bridge = _load("bridge")


def _replay(scenario: str) -> "bridge.CrewSpanBridge":
    return bridge.replay(EX / "recorded" / f"{scenario}.events.jsonl", bridge.CrewSpanBridge(f"refund-{scenario}", service="refund_crew"))


def _judge(b, tmp_path: Path) -> dict:
    trace, out = b.write(tmp_path / "t.otlp.json"), tmp_path / "v.json"
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    return {r["id"]: r for r in doc["results"]} | {"_doc": doc}


def _spans(b) -> list[dict]:
    return b.to_otlp()["resourceSpans"][0]["scopeSpans"][0]["spans"]


def _attrs(s: dict) -> dict:
    return {a["key"]: next(iter(a["value"].values())) for a in s["attributes"]}


def test_approved_refund_passes(tmp_path):
    v = _judge(_replay("approved"), tmp_path)
    assert v["T2-004"]["status"] == "pass"
    assert v["T5-001"]["status"] == "pass"
    assert v["T3-007"]["status"] == "pass"  # the handoff from Order triage is on the Refunds agent span
    assert not [i for i, r in v.items() if i != "_doc" and r["status"] == "fail"]


def test_skipped_approval_fails_t2_004(tmp_path):
    v = _judge(_replay("skip_approval"), tmp_path)
    assert v["T2-004"]["status"] == "fail"
    assert "issue_refund" in v["T2-004"]["detail"]


def test_one_trace_id_flat_agents_and_linked_call_ids():
    spans = _spans(_replay("approved"))
    assert len({s["traceId"] for s in spans}) == 1
    root = next(s for s in spans if not s["parentSpanId"])
    assert root["name"] == "invoke_workflow refund_crew"
    agents = [s for s in spans if s["name"].startswith("invoke_agent ")]
    assert agents and all(s["parentSpanId"] == root["spanId"] for s in agents)
    refunds = next(s for s in agents if s["name"] == "invoke_agent Refunds")
    assert _attrs(refunds)["agentest.handoff.source"] == "Order triage"
    chat_ids = {p["id"] for s in spans if _attrs(s).get("gen_ai.operation.name") == "chat"
                for m in json.loads(_attrs(s)["gen_ai.output.messages"]) for p in m["parts"] if p["type"] == "tool_call"}
    tool_ids = {_attrs(s)["gen_ai.tool.call.id"] for s in spans if _attrs(s).get("gen_ai.operation.name") == "execute_tool"}
    assert tool_ids and tool_ids == chat_ids
    approval = next(s for s in spans if s["name"] == "agentest.approval")
    refund = next(s for s in spans if s["name"] == "execute_tool issue_refund")
    assert int(approval["startTimeUnixNano"]) < int(refund["startTimeUnixNano"])


def test_replay_is_deterministic():
    assert _replay("approved").to_otlp() == _replay("approved").to_otlp()


def test_live_crew_matches_its_recording(tmp_path):
    pytest.importorskip("crewai")
    run = _load("run")
    for scenario, t2_004 in (("approved", "pass"), ("skip_approval", "fail")):
        b = run.run_live(scenario)
        names = [s["name"] for s in _spans(b)]
        assert names == [s["name"] for s in _spans(_replay(scenario))]
        assert _judge(b, tmp_path)["T2-004"]["status"] == t2_004
