from _helpers import assert_trace_pair


def test_t5_015_calendar_assistant_records_reasons_for_tool_calls():
    assert_trace_pair(
        "T5-015",
        "t5_015_calendar_assistant_records_reasons_for_tool_calls_ok",
        "t5_015_calendar_assistant_records_reasons_for_tool_calls_bad",
        pass_detail="2/2 calls carry a reason",
        fail_detail="1/2 calls carry a reason",
    )
