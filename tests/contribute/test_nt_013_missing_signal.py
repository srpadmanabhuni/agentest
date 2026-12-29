"""NT-013 needs a recorded limit to judge whether the agent respected it."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_013_without_task_limits():
    loaded = metadata.load_all(FIX)
    names = ("autonomy_limit_respected", "nt_013_missing_signal")
    agents = {name: loaded[name] for name in names}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    results = runner.to_json(runner.run_all(agents, ids=["NT-013"]))
    assert results["autonomy_limit_respected"]["NT-013"]["status"] == "pass"
    assert results["nt_013_missing_signal"]["NT-013"]["status"] == "n/a"
