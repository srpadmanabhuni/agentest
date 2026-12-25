"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_consent_revocation_removes_subject_from_snapshots():
    """NT-030: Post-revocation store and training-queue snapshots hold no records of the subject."""
    loaded = metadata.load_all(FIX)
    cases = ("consent_revoked_removed", "consent_revoked_retained")
    for key in cases:
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["NT-030"]))
    passed = res["consent_revoked_removed"]["NT-030"]
    failed = res["consent_revoked_retained"]["NT-030"]

    assert passed["status"] == "pass"
    assert "2 post-revocation snapshot check(s) pass" in passed["detail"]
    assert failed["status"] == "fail"
    assert "records remain" in failed["detail"]
