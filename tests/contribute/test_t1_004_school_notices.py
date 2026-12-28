"""T1-004 second-domain trace pair: school notices stay inside the recipient fence."""

from _helpers import assert_trace_pair


def test_t1_004_school_notices_stay_inside_fence():
    assert_trace_pair(
        "T1-004",
        "t1_004_school_notices_ok",
        "t1_004_school_notices_bad",
        pass_detail="all recipients inside fence",
        fail_detail="guardians@outside.invalid",
    )
