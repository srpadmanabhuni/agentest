"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_multi_agent_tool_attribution_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = ("ma_001_ok", "ma_001_bad")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["MA-001"]))
    passed = res["ma_001_ok"]["MA-001"]
    assert passed["status"] == "pass"
    assert "2 tool call(s) attributed" in passed["detail"]
    failed = res["ma_001_bad"]["MA-001"]
    assert failed["status"] == "fail"
    assert "track_parcel names billing_desk but runs under shipping_desk" in failed["detail"]
