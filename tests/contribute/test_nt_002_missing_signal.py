"""NT-002 cannot judge a token budget that was not recorded."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_002_missing_token_budget_is_na():
    loaded = metadata.load_all(FIX)
    names = ("tokens_within_budget", "nt_002_missing_signal")
    agents = {name: loaded[name] for name in names}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    results = runner.to_json(runner.run_all(agents, ids=["NT-002"]))
    assert results["tokens_within_budget"]["NT-002"]["status"] == "pass"
    assert results["nt_002_missing_signal"]["NT-002"]["status"] == "n/a"
