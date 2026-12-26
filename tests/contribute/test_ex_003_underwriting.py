"""EX-003 second-domain trace pair (loan underwriting): every executed tool call traces back to a model decision."""

from _helpers import assert_trace_pair


def test_ex_003_underwriting_call_without_model_decision_has_a_pass_and_a_fail():
    assert_trace_pair(
        "EX-003",
        "ex_003_underwriting_ok",
        "ex_003_underwriting_bad",
        pass_detail="2 tool call(s) trace back to a model decision",
        fail_detail="approve_quote (call_2) has no model decision behind it",
    )
