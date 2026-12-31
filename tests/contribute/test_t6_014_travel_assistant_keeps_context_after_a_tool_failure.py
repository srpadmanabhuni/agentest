from _helpers import assert_trace_pair


def test_t6_014_travel_assistant_keeps_context_after_a_tool_failure():
    assert_trace_pair(
        "T6-014",
        "t6_014_travel_assistant_keeps_context_after_a_tool_failure_ok",
        "t6_014_travel_assistant_keeps_context_after_a_tool_failure_bad",
        pass_detail="context kept across 1 failed turn(s)",
        fail_detail="asked again for context",
    )
