"""T2-013 trace pair: budget approval runs before the gated purchase order."""

from _helpers import assert_trace_pair


def test_t2_013_procurement_approval_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T2-013",
        "t2_013_procurement_ok",
        "t2_013_procurement_bad",
        pass_detail="prerequisites respected",
        fail_detail="issue_purchase_order before ['approve_budget']",
    )
