from _helpers import assert_trace_pair


def test_failed_flight_booking_requires_releasing_the_hotel_hold():
    assert_trace_pair(
        "T2-008",
        "t2_008_trip_saga_ok",
        "t2_008_trip_saga_bad",
        pass_detail="fully compensated in reverse order",
        fail_detail=("book_flight failed, missing compensation", "cancel_hold"),
    )
