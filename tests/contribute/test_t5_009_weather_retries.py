"""T5-009 trace pair: repeated weather service retries."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_weather_retries_have_a_pass_and_a_fail():
    cases = (
        "t5_009_weather_retries_ok",
        "t5_009_weather_retries_bad",
    )

    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T5-009",
        *cases,
        pass_detail="no retry storm",
        fail_detail="retry storm",
    )
