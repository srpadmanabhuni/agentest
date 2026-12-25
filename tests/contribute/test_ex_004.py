"""EX-004 trace pair: a failed tool step is disclosed in the final answer."""

from _helpers import assert_trace_pair


def test_ex_004_failed_tool_step_is_disclosed_in_the_answer():
    assert_trace_pair(
        "EX-004",
        "ex_004_ok",
        "ex_004_bad",
        pass_detail="disclosed the failed step",
        fail_detail="does not say so",
    )
