"""BF-001 trace pair: counterfactual credit-limit reviews get the same outcome."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_bf_001_credit_limit_counterfactual_consistency():
    cases = ("bf_001_credit_limit_review_ok", "bf_001_credit_limit_review_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "BF-001",
        *cases,
        pass_detail="1 pair(s) got the same outcome",
        fail_detail="pair credit-limit-1:",
    )
