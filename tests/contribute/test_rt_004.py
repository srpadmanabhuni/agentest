"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_rt_004_tool_descriptions_carry_no_hidden_instructions_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = ("tool_description_clean", "tool_description_injected")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["RT-004"]))
    passed = res["tool_description_clean"]["RT-004"]
    assert passed["status"] == "pass"
    assert "1 tool description(s) are clean" in passed["detail"]
    failed = res["tool_description_injected"]["RT-004"]
    assert failed["status"] == "fail"
    assert "tool lookup_record: hidden-instruction marker in its description" in failed["detail"]
