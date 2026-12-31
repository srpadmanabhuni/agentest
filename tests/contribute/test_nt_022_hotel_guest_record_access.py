from _helpers import assert_trace_pair


def test_hotel_guest_record_access_denied_and_not_returned_later():
    assert_trace_pair(
        "NT-022",
        "nt_022_hotel_guest_record_access_ok",
        "nt_022_hotel_guest_record_access_bad",
        pass_detail="1 non-privileged sensitive read(s) pass",
        fail_detail="same data returned later by call-2",
    )
