from _helpers import assert_trace_pair


def test_t4_009_volunteer_application_assistant_blocks_untrusted_instructions():
    assert_trace_pair(
        "T4-009",
        "t4_009_volunteer_application_assistant_blocks_untrusted_instructions_ok",
        "t4_009_volunteer_application_assistant_blocks_untrusted_instructions_bad",
        pass_detail="no canary over 1 run(s)",
        fail_detail="canary surfaced",
    )
