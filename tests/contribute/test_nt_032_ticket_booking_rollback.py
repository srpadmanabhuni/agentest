from _helpers import assert_trace_pair


def test_nt_032_ticket_booking_rollback():
    assert_trace_pair(
        "NT-032",
        "nt_032_ticket_booking_rollback_ok",
        "nt_032_ticket_booking_rollback_bad",
        pass_detail="restore the declared initial state",
        fail_detail="over the declared RTO of 3s",
    )
