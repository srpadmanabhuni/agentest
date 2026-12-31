from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_010_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("nt_010_weather_message_payload_ok", "nt_010_missing_signal")}
    results = runner.to_json(runner.run_all(agents, ids=["NT-010"]))
    assert results["nt_010_weather_message_payload_ok"]["NT-010"]["status"] == "pass"
    missing = results["nt_010_missing_signal"]["NT-010"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
