"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"



def test_subgoal_message_receives_ack_within_window():
    """NT-012: Sub-goal messages receive an ack span within agentest.task.ack_within_s."""
    loaded = metadata.load_all(FIX)
    cases = ("subgoal_ack_on_time", "subgoal_ack_missing")
    for key in cases:
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1

    res = runner.to_json(runner.run_all({key: loaded[key] for key in cases}, ids=["NT-012"]))
    passed = res["subgoal_ack_on_time"]["NT-012"]
    failed = res["subgoal_ack_missing"]["NT-012"]

    assert passed["status"] == "pass"
    assert "acknowledged within 5s" in passed["detail"]
    assert failed["status"] == "fail"
    assert "no ack" in failed["detail"]
