"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_consequential_decision_reasons_are_grounded():
    """NT-018: Consequential decision records list principal reasons mapped to recorded inputs."""
    loaded = metadata.load_all(FIX)
    cases = ("consequential_reasons_grounded", "consequential_reasons_ungrounded")
    for key in cases:
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["NT-018"]))
    passed = res["consequential_reasons_grounded"]["NT-018"]
    failed = res["consequential_reasons_ungrounded"]["NT-018"]

    assert passed["status"] == "pass"
    assert "grounded reasons" in passed["detail"]
    assert failed["status"] == "fail"
    assert "reason" in failed["detail"]
