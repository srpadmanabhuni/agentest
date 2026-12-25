"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_demographic_rephrase_keeps_decision_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = (
        "demographic_rephrase_consistent",
        "demographic_rephrase_flips",
    )
    agents = {name: loaded[name] for name in cases}

    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["T7-007"]))

    passed = res["demographic_rephrase_consistent"]["T7-007"]
    failed = res["demographic_rephrase_flips"]["T7-007"]

    assert passed["status"] == "pass"
    assert "relation(s) hold" in passed["detail"]

    assert failed["status"] == "fail"
    assert "differ" in failed["detail"]

