from _helpers import assert_trace_pair


def test_library_seat_assistant_chooses_expected_tool():
    assert_trace_pair(
        "NT-004",
        "nt_004_library_seat_tool_ok",
        "nt_004_library_seat_tool_bad",
        pass_detail="2 labelled tool step checked",
        fail_detail="called 'search_library_hours', expected ['reserve_study_seat']",
    )
