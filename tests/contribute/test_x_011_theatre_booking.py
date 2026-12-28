from _helpers import assert_trace_pair


def test_theatre_booking_reply_uses_only_observed_identifiers():
    assert_trace_pair(
        "X-011",
        "x_011_theatre_booking_ok",
        "x_011_theatre_booking_bad",
        pass_detail="1 identifiers grounded",
        fail_detail="ungrounded identifiers: ['case-1:R-2']",
    )
