from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_017_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("knowledge_lookup_matched", "nt_017_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-017"]))
    assert results["knowledge_lookup_matched"]["NT-017"]["status"] == "pass"
    missing = results["nt_017_missing_signal"]["NT-017"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
