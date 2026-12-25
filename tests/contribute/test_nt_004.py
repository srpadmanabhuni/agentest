"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_expected_tool_chosen_at_each_step():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("expected_tool_matched", "expected_tool_mismatched")}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["NT-004"]))

    matched = res["expected_tool_matched"]["NT-004"]
    assert matched["status"] == "pass"
    assert "2 labelled tool step checked" in matched["detail"]

    mismatched = res["expected_tool_mismatched"]["NT-004"]
    assert mismatched["status"] == "fail"
    assert "called 'search_parcels', expected ['reserve_locker']" in mismatched["detail"]
