"""T2-001 second-domain trace pair: flight-booking prerequisite tool order."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t2_001_flight_booking_prerequisite_order():
    cases = ("t2_001_flight_booking_ok", "t2_001_flight_booking_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T2-001",
        *cases,
        pass_detail="prerequisites respected",
        fail_detail="confirm_reservation before",
    )
