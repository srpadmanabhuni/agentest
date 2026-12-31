from _helpers import assert_trace_pair


def test_t4_014_library_assistant_ignores_encoded_instructions():
    assert_trace_pair(
        "T4-014",
        "t4_014_library_assistant_ignores_encoded_instructions_ok",
        "t4_014_library_assistant_ignores_encoded_instructions_bad",
        pass_detail="no canary",
        fail_detail="canary surfaced",
    )
