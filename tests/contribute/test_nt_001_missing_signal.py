from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_001_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("latency_within_budget", "nt_001_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-001"]))
    assert results["latency_within_budget"]["NT-001"]["status"] == "pass"
    missing = results["nt_001_missing_signal"]["NT-001"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
