"""T2-008 second-domain trace pair: trip booking compensation after a failure."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t2_008_trip_saga_compensates_hotel_hold():
    cases = ("t2_008_trip_saga_ok", "t2_008_trip_saga_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T2-008",
        *cases,
        pass_detail="fully compensated",
        fail_detail="cancel_hotel_hold",
    )
