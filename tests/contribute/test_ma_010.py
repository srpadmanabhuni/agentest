"""MA-010 trace pair: approval-gated actions run only inside the supervisor's delegation chain."""

from _helpers import assert_trace_pair


def test_ma_010_approval_gated_tool_runs_inside_supervisor_chain_has_a_pass_and_a_fail():
    assert_trace_pair(
        "MA-010",
        "ma_010_delegation_ok",
        "ma_010_delegation_bad",
        pass_detail="1 gated call(s) inside the supervisor chain",
        fail_detail="issue_refund ran under billing <- intake, outside supervisor's chain",
    )
