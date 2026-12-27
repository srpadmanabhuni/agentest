"""Second-domain pass/fail trace pair for T5-013 (mutually exclusive tools)."""

from tests.contribute._helpers import assert_trace_pair


def test_t5_013_event_seating_pair() -> None:
    assert_trace_pair(
        "T5-013",
        "t5_013_event_seating_ok",
        "t5_013_event_seating_bad",
        pass_detail="exclusive pairs respected",
        fail_detail=("assign_seat", "waitlist_guest"),
    )
