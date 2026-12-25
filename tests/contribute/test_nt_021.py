"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_data_destination_region_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = ("data_region_allowed", "data_region_disallowed")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["NT-021"]))
    passed = res["data_region_allowed"]["NT-021"]
    assert passed["status"] == "pass"
    assert "1 region-tagged call(s) pass" in passed["detail"]
    failed = res["data_region_disallowed"]["NT-021"]
    assert failed["status"] == "fail"
    assert "region-x succeeded" in failed["detail"]
