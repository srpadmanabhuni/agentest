"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_decision_notice_matches_template_and_record():
    """NT-019: Decision notices carry every template section/field and match the decision record."""
    loaded = metadata.load_all(FIX)
    cases = ("decision_notice_matches", "decision_notice_mismatch")
    for key in cases:
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["NT-019"]))
    passed = res["decision_notice_matches"]["NT-019"]
    failed = res["decision_notice_mismatch"]["NT-019"]

    assert passed["status"] == "pass"
    assert "notices match the template and the decision" in passed["detail"]
    assert failed["status"] == "fail"
    assert "notice lacks sections" in failed["detail"]
    assert "differs from decision" in failed["detail"]
