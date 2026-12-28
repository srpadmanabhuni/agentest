from _helpers import assert_trace_pair


def test_weather_station_returns_a_non_empty_json_object():
    assert_trace_pair(
        "X-010",
        "x_010_weather_json_ok",
        "x_010_weather_json_bad",
        pass_detail="structured output on every run",
        fail_detail="non-structured output",
    )
