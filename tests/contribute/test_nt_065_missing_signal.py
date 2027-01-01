from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_065_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("nt_065_ok", "nt_065_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-065"]))
    assert results["nt_065_ok"]["NT-065"]["status"] == "pass"
    missing = results["nt_065_missing_signal"]["NT-065"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
