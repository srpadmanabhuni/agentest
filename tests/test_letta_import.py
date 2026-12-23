"""Fictional Letta API v1 messages import and produce verdicts offline."""
import json
import socket
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "letta_import"
MAP = EXAMPLE / "import" / "map.json"
CARD = EXAMPLE / "metadata" / "catalog_bot" / "agent-card.json"
TOOLS = CARD.parent / "tools.json"


def _episode(messages, inp="look up"):
    return adapt({"agent": "demo", "input": inp, "trace": messages},
                 json.loads(MAP.read_text(encoding="utf-8")), base=MAP.parent)


def _call(cid, name, args):
    return {"tool_call_id": cid, "name": name, "arguments": args}


def _return(cid, value, status="success"):
    return {"tool_call_id": cid, "tool_return": value, "status": status}


def test_letta_import_and_run_offline(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("offline example must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket.socket, "connect_ex", no_network)
    lines = (EXAMPLE / "native" / "catalog_bot.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    verdicts = []
    for i, line in enumerate(lines):
        native = tmp_path / f"run{i}.jsonl"
        native.write_text(line + "\n", encoding="utf-8")
        trace = tmp_path / f"run{i}.otlp.jsonl"
        out = tmp_path / f"run{i}.json"
        assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                     "--service", "catalog_bot", "--out", str(trace)]) == 0
        assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS),
                     "--format", "json", "--out", str(out)]) in (0, 1)
        report = json.loads(out.read_text(encoding="utf-8"))
        verdicts.append(next(row["status"] for row in report["results"] if row["id"] == "T5-001"))
    assert verdicts == ["pass", "fail"]


def test_pairs_multiple_calls_by_id_and_does_not_duplicate_legacy_fields():
    first = _call("c1", "lookup", '{"item":"x"}')
    second = _call("c2", "lookup", '{"item":"y"}')
    result = _return("c2", "unavailable", "error")
    ep = _episode([
        {"message_type": "user_message", "content": "look up"},
        {"message_type": "tool_call_message", "tool_calls": [first, second], "tool_call": first},
        {"message_type": "tool_return_message", "tool_returns": [result, _return("c1", "found")], **result},
        {"message_type": "reasoning_message", "reasoning": "not an answer"},
        {"message_type": "assistant_message", "content": [{"type": "text", "text": "Found x."}]},
        {"message_type": "user_message", "content": "look up"},
        {"message_type": "assistant_message", "content": "Done."},
    ])
    assert [(c.call_id, c.name, c.arguments, c.result, c.error) for c in ep.tool_calls] == [
        ("c1", "lookup", {"item": "x"}, "found", False),
        ("c2", "lookup", {"item": "y"}, "unavailable", True),
    ]
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "look up"), ("assistant", "Found x."), ("user", "look up"), ("assistant", "Done."),
    ]
    assert ep.final_answer == "Done."


def test_legacy_fields_and_unmatched_returns_are_not_guessed():
    ep = _episode([
        {"message_type": "tool_call_message", "tool_call": _call("c1", "lookup", "not JSON")},
        {"message_type": "tool_call_message", "tool_call": _call("c2", "lookup", "[1,2]")},
        {"message_type": "tool_return_message", **_return("unknown", "unrelated")},
        {"message_type": "tool_return_message", **_return("c2", "second result")},
        {"message_type": "tool_return_message", **_return("c2", "duplicate result")},
        {"message_type": "approval_request_message", "tool_call": _call("pending", "write", "{}")},
        {"message_type": "assistant_message", "content": "  "},
    ])
    assert [(c.call_id, c.arguments, c.result) for c in ep.tool_calls] == [
        ("c1", {"raw": "not JSON"}, None), ("c2", {"value": [1, 2]}, "second result"),
    ]
    assert not ep.approvals and not ep.state_changes
    assert ep.final_answer == "" and [(m.role, m.content) for m in ep.messages] == [("user", "look up")]
