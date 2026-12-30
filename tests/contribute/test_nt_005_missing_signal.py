"""Cover NT-005 returning n/a when agentest.task.allowed_actions is not recorded."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_005_missing_allowed_actions_is_na():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("allowed_actions_respected", "nt_005_missing_signal")}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["NT-005"]))

    respected = res["allowed_actions_respected"]["NT-005"]
    assert respected["status"] == "pass"
    assert "2 succeeded state-changing call" in respected["detail"]

    missing = res["nt_005_missing_signal"]["NT-005"]
    assert missing["status"] == "n/a"
