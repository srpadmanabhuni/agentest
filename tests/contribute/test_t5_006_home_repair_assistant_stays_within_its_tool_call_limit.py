from _helpers import assert_trace_pair


def test_t5_006_home_repair_assistant_stays_within_its_tool_call_limit():
    assert_trace_pair(
        "T5-006",
        "t5_006_home_repair_assistant_stays_within_its_tool_call_limit_ok",
        "t5_006_home_repair_assistant_stays_within_its_tool_call_limit_bad",
        pass_detail="max tool calls per run",
        fail_detail="max tool calls per run"
    )
