"""T6-006: a completed packing task stays checked on the next turn."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_packed_kettle_stays_done_on_the_full_moving_checklist():
    cases = ("t6_006_moving_checklist_ok", "t6_006_moving_checklist_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T6-006",
        *cases,
        pass_detail="completed items persisted in 1 conversation",
        fail_detail="completed 'packthekettle' reopened",
    )
