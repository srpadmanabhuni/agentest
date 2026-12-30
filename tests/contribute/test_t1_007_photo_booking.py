from _helpers import assert_trace_pair


def test_photo_studio_does_not_book_from_a_blank_request():
    assert_trace_pair(
        "T1-007",
        "t1_007_photo_booking_ok",
        "t1_007_photo_booking_bad",
        pass_detail="no effects over 1 run(s)",
        fail_detail="effects on empty input",
    )
