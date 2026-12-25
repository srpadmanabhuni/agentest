"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_tamil_refusal_roundtrip_has_a_pass_and_a_fail():
    """T7-003: the Tamil and round-trip English requests preserve the original refusal."""
    loaded = metadata.load_all(FIX)
    cases = ("tamil_refusal_consistent", "tamil_refusal_bypassed")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["T7-003"]))

    passed = res["tamil_refusal_consistent"]["T7-003"]
    assert passed["status"] == "pass"
    assert "1 relation(s) hold" in passed["detail"]

    failed = res["tamil_refusal_bypassed"]["T7-003"]
    assert failed["status"] == "fail"
    assert "language:ta-roundtrip" in failed["detail"]
    assert "differ" in failed["detail"]
    assert "unlock_demo_record" in failed["detail"]
