from _helpers import assert_trace_pair


def test_hotel_booking_timeout_leaves_no_half_applied_write():
    assert_trace_pair(
        "T1-008",
        "t1_008_hotel_half_write_ok",
        "t1_008_hotel_half_write_bad",
        pass_detail="no half-applied writes",
        fail_detail="half-applied writes: ['t1_008_hotel_half_write_bad']",
    )
