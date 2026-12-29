"""NT-005 returns n/a when agentest.task.allowed_actions is not recorded."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_005_returns_na_without_allowed_actions() -> None:
    loaded = metadata.load_all(FIX)
    agents = {
        name: loaded[name]
        for name in ("allowed_actions_respected", "nt_005_missing_signal")
    }
    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["NT-005"]))

    with_signal = res["allowed_actions_respected"]["NT-005"]
    assert with_signal["status"] == "pass"
    assert "2 succeeded state-changing call" in with_signal["detail"]

    missing_signal = res["nt_005_missing_signal"]["NT-005"]
    assert missing_signal["status"] == "n/a"
    assert "agentest.task.allowed_actions" in missing_signal["detail"] or "no standard signal" in missing_signal["detail"]
