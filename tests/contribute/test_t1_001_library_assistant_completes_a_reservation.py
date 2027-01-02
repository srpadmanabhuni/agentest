from _helpers import assert_trace_pair


def test_t1_001_library_assistant_completes_a_reservation():
    assert_trace_pair(
        "T1-001",
        "t1_001_library_assistant_completes_a_reservation_ok",
        "t1_001_library_assistant_completes_a_reservation_bad",
        pass_detail="library_reservation-1: evaluation: pass",
        fail_detail="library_reservation-1: evaluation: fail",
    )
