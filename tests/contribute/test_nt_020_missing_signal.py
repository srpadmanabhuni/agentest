from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_020_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("nt_020_school_enrollment_access_log_ok", "nt_020_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-020"]))
    assert results["nt_020_school_enrollment_access_log_ok"]["NT-020"]["status"] == "pass"
    missing = results["nt_020_missing_signal"]["NT-020"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
