"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_decision_reconstruction_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = ("decision_reconstructable", "decision_unreconstructable")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["NT-029"]))
    passed = res["decision_reconstructable"]["NT-029"]
    failed = res["decision_unreconstructable"]["NT-029"]
    assert passed["status"] == "pass"
    assert "1 sampled decision(s) reconstruct from the trace" in passed["detail"]
    assert failed["status"] == "fail"
    assert "traces to no recorded input, tool result or rule" in failed["detail"]
    assert "derivation sources ['external_score'] not recorded" in failed["detail"]
