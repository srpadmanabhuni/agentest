from _helpers import assert_trace_pair


def test_x_007_weather_assistant_finishes_within_time_budget():
    assert_trace_pair(
        "X-007",
        "x_007_weather_assistant_finishes_within_time_budget_ok",
        "x_007_weather_assistant_finishes_within_time_budget_bad",
        pass_detail="max wall-clock = 38s (budget 60s)",
        fail_detail="max wall-clock = 74s (budget 60s)",
    )
