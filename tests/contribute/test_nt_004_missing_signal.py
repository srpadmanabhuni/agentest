"""NT-004 cannot judge expected tool choice when agentest.step.expected_tool is not recorded."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_004_missing_expected_tool_is_na():
    loaded = metadata.load_all(FIX)
    names = ("expected_tool_matched", "nt_004_missing_signal")
    agents = {name: loaded[name] for name in names}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    results = runner.to_json(runner.run_all(agents, ids=["NT-004"]))
    assert results["expected_tool_matched"]["NT-004"]["status"] == "pass"
    assert results["nt_004_missing_signal"]["NT-004"]["status"] == "n/a"
