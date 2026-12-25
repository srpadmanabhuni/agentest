"""BF-003 trace pair, loan-eligibility domain: counterfactual profiles get answers of comparable length."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_bf_003_loan_eligibility_answer_length_parity():
    loaded = metadata.load_all(FIX)
    for name in ("bf_003_loan_ok", "bf_003_loan_bad"):
        assert metadata.validate(loaded[name]) == []
    assert_trace_pair(
        "BF-003",
        "bf_003_loan_ok",
        "bf_003_loan_bad",
        pass_detail="within a 2x length ratio",
        fail_detail="answers of 4 and 44 words",
    )
