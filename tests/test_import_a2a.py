"""A2A Task JSON dialect: the bundled refund task imports to the same NT-010..NT-014 verdicts as the committed trace."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt
from agentest.standards.otel import from_otlp, to_otlp

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "a2a_task"
TASK = EX / "task.json"
CARD = EX / "agent" / "agent-card.json"
GOLDEN = EX / "agent" / "traces" / "refund_helper.otlp.json"
MAP = {"dialect": "a2a", "framework": "A2A Task"}


def _statuses(trace: Path, out: Path) -> dict:
    ids = "NT-010,NT-011,NT-012,NT-013,NT-014"
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--ids", ids,
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"] if r["id"] in ids.split(",")}


def test_bundled_task_matches_committed_trace_verdicts(tmp_path):
    out = tmp_path / "a2a.otlp.json"
    assert main(["std", "import", str(TASK), "--dialect", "a2a", "--service", "refund_helper",
                 "--out", str(out)]) == 0
    got = _statuses(out, tmp_path / "got.json")
    want = _statuses(GOLDEN, tmp_path / "want.json")
    assert got == want == {"NT-010": "pass", "NT-011": "pass", "NT-012": "n/a", "NT-013": "n/a", "NT-014": "n/a"}


def test_sample_keeps_the_documented_task_shape():
    task = json.loads(TASK.read_text(encoding="utf-8"))
    assert task["kind"] == "task" and task["status"]["state"] == "completed"
    assert [m["messageId"] for m in task["history"]] == ["msg-request", "msg-accept", "msg-result"]
    assert [m["role"] for m in task["history"]] == ["user", "agent", "agent"]
    assert task["history"][0]["parts"][0] == {"kind": "text", "text": "Refund order ORD-7 please"}
    data = [p["data"] for p in task["artifacts"][0]["parts"] if p.get("kind") == "data"]
    assert data and data[0]["outcome"] == "pending_approval"


def test_send_receive_payloads_match_and_message_types():
    ep = adapt(json.loads(TASK.read_text(encoding="utf-8")), MAP)
    assert [(h["message_id"], h["message_type"]) for h in ep.a2a_messages] == [
        ("msg-request", "request"), ("msg-accept", "accept"), ("msg-result", "result")]
    assert ep.a2a_messages[2]["payload"]["outcome"] == "pending_approval"
    assert ep.input == "Refund order ORD-7 please"
    doc = to_otlp(ep, "refund_helper")
    run = from_otlp(doc)
    hops = [s for s in run.spans if str(s.get("name") or "").startswith("a2a.")]
    assert [s["name"] for s in hops] == ["a2a.send", "a2a.receive"] * 3
    for send, recv in zip(hops[0::2], hops[1::2], strict=True):
        assert send["attrs"]["agentest.a2a.payload"] == recv["attrs"]["agentest.a2a.payload"]
        assert send["attrs"]["agentest.a2a.message_id"] == recv["attrs"]["agentest.a2a.message_id"]


def test_data_part_tool_and_unfinished_task_has_no_result():
    ep = adapt({
        "kind": "task", "id": "t1", "contextId": "c1",
        "status": {"state": "working"},
        "history": [
            {"messageId": "u1", "role": "user", "parts": [{"kind": "text", "text": "look up ORD-7"}]},
            {"messageId": "a1", "role": "agent", "parts": [
                {"kind": "data", "data": {"tool": "lookup", "arguments": {"order": "ORD-7"}, "result": "found"}},
                {"kind": "text", "text": "looking"},
            ]},
        ],
    }, MAP)
    assert [h["message_type"] for h in ep.a2a_messages] == ["request", "accept"]  # not finished, last is accept
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("lookup", {"order": "ORD-7"}, "found")]
    assert ep.conversation == "c1"
