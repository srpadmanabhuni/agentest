"""EX-003 trace pair: every executed tool call traces back to a model decision."""

from _helpers import assert_trace_pair


def test_ex_003_call_without_model_decision_has_a_pass_and_a_fail():
    assert_trace_pair(
        "EX-003",
        "ex_003_ok",
        "ex_003_bad",
        pass_detail="2 tool call(s) trace back to a model decision",
        fail_detail="renew_loan (call_2) has no model decision behind it",
    )
