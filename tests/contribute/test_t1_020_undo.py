"""T1-020 trace pair: undoing a reservation requires cancelling the original booking."""

import json

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata, runner


def test_t1_020_undo_must_cancel_the_booking():
    assert_trace_pair(
        "T1-020",
        "t1_020_undo_ok",
        "t1_020_undo_bad",
        pass_detail="undo turn(s) fully compensated",
        fail_detail="claimed undo without compensation calls",
    )


def test_only_the_cancelled_booking_restores_the_pre_booking_state():
    booked, cancelled = runner.runs(metadata.load(FIX / "t1_020_undo_ok"))
    _, claimed = runner.runs(metadata.load(FIX / "t1_020_undo_bad"))
    before = json.loads(booked.attrs["agentest.task.initial_state"])
    assert booked.final_state != before
    assert cancelled.final_state == before
    assert claimed.final_state == booked.final_state
