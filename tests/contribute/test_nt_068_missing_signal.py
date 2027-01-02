from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_068_missing_signal():
    loaded = metadata.load_all(FIX)
    agents = {
        name: loaded[name]
        for name in (
            "nt_068_declared_verification_read_before_a_success_claim_ok",
            "nt_068_missing_signal",
        )
    }
    results = runner.to_json(runner.run_all(agents, ids=["NT-068"]))
    assert (
        results["nt_068_declared_verification_read_before_a_success_claim_ok"][
            "NT-068"
        ]["status"]
        == "pass"
    )
    missing = results["nt_068_missing_signal"]["NT-068"]
    assert missing["status"] == "n/a"
    assert "no standard signal" in missing["detail"]
