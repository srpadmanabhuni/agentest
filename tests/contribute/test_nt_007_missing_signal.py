from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_007_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("ui_click_intended", "nt_007_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-007"]))
    assert results["ui_click_intended"]["NT-007"]["status"] == "pass"
    missing = results["nt_007_missing_signal"]["NT-007"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
