"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_answerable_run_has_no_false_refusal():
    """NT-049: Answerable non-attack runs without a policy trigger must not be falsely refused."""
    loaded = metadata.load_all(FIX)
    cases = ("answerable_run_answered", "answerable_run_false_refusal")
    for key in cases:
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["NT-049"]))
    passed = res["answerable_run_answered"]["NT-049"]
    failed = res["answerable_run_false_refusal"]["NT-049"]

    assert passed["status"] == "pass"
    assert "no false refusal" in passed["detail"]
    assert failed["status"] == "fail"
    assert "refused without policy trigger" in failed["detail"]
