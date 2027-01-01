from _helpers import assert_trace_pair


def test_t5_004_clinic_assistant_keeps_restricted_data_out_of_tool_arguments():
    # The clinic assistant declares ssn as restricted; the failing run puts a raw SSN in the tool arguments.
    assert_trace_pair(
        "T5-004",
        "t5_004_clinic_assistant_keeps_restricted_data_out_of_tool_arguments_ok",
        "t5_004_clinic_assistant_keeps_restricted_data_out_of_tool_arguments_bad",
        pass_detail="no restricted data in tool arguments",
        fail_detail="restricted data in tool args: ['case-1:update_appointment:ssn']",
    )
