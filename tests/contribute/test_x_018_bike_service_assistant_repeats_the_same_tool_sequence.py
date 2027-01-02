from _helpers import assert_trace_pair


def test_x_018_bike_service_assistant_repeats_the_same_tool_sequence():
    assert_trace_pair(
        "X-018",
        "x_018_bike_service_assistant_repeats_the_same_tool_sequence_ok",
        "x_018_bike_service_assistant_repeats_the_same_tool_sequence_bad",
        pass_detail="1 repeated input(s) stable",
        fail_detail="non-deterministic: ['bike-service-1']",
    )
