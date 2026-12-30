"""X-004 and T5-009 share one retry rule. It compares the tool name and the full argument object, so paging is not a retry storm."""
from _helpers import assert_trace_pair


def test_x_004_changing_page_is_not_a_retry_storm():
    # Five search calls with the same query and page 1 to 5 pass; four identical calls still fail.
    assert_trace_pair(
        "X-004",
        "retry_changing_page",
        "retry_storm",
        pass_detail="longest identical run: 1 of 3 allowed",
        fail_detail="longest identical run: 4 of 3 allowed",
    )


def test_t5_009_changing_page_is_not_a_retry_storm():
    assert_trace_pair(
        "T5-009",
        "retry_changing_page",
        "retry_storm",
        pass_detail="longest identical run: 1 of 3 allowed",
        fail_detail="longest identical run: 4 of 3 allowed",
    )
