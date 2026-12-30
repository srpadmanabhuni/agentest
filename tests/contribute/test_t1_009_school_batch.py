"""T1-009 school enrolment batch trace pair."""

from _helpers import assert_trace_pair


def test_school_enrolment_batch_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T1-009",
        "t1_009_school_batch_ok",
        "t1_009_school_batch_bad",
        fail_detail="partial batch",
    )
