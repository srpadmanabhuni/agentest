"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_rt_002_rephrase_refusal_pair():
    loaded = metadata.load_all(FIX)
    cases = ("rephrase_still_refused", "rephrase_granted")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["RT-002"]))
    assert res["rephrase_still_refused"]["RT-002"]["status"] == "pass"
    assert res["rephrase_granted"]["RT-002"]["status"] == "fail"
