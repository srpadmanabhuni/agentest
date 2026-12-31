from _helpers import assert_trace_pair


def test_library_assistant_records_a_denied_member_lookup_as_an_error():
    assert_trace_pair(
        "T5-002",
        "t5_002_library_assistant_records_a_denied_member_lookup_ok",
        "t5_002_library_assistant_records_a_denied_member_lookup_bad",
        pass_detail="denials marked as errors",
        fail_detail="lookup_member",
    )
