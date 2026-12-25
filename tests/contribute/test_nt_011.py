"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_a2a_handover_schema_has_a_pass_and_a_fail():
    """NT-011: A2A handover messages must follow the declared schema."""
    loaded = metadata.load_all(FIX)

    cases = ("a2a_schema_valid", "a2a_schema_invalid")
    agents = {name: loaded[name] for name in cases}

    for agent in agents.values():
        assert metadata.validate(agent) == []
        assert len(metadata.trace_files(agent)) == 1

    res = runner.to_json(runner.run_all(agents, ids=["NT-011"]))

    passed = res["a2a_schema_valid"]["NT-011"]
    failed = res["a2a_schema_invalid"]["NT-011"]

    assert passed["status"] == "pass"
    assert "3 handover message(s) follow the declared schema" in passed["detail"]

    assert failed["status"] == "fail"
    assert "msg-result: missing outcome" in failed["detail"]
