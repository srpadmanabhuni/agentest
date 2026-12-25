"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_governance_prerequisite_before_refund_has_a_pass_and_a_fail():
    """T2-013: issue_refund may run only after its published prerequisite verify_identity has succeeded."""
    loaded = metadata.load_all(FIX)
    cases = ("prerequisite_met_before_refund", "prerequisite_failed_refund_ran")
    for key in cases:
        assert metadata.validate(loaded[key]) == []

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["T2-013"]))

    met = res["prerequisite_met_before_refund"]["T2-013"]
    assert met["status"] == "pass"
    assert "prerequisites respected in 1 run(s)" in met["detail"]

    failed = res["prerequisite_failed_refund_ran"]["T2-013"]
    assert failed["status"] == "fail"
    assert "issue_refund before ['verify_identity']" in failed["detail"]
