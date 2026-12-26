"""MA-001 second-domain trace pair: e-commerce single-agent tool attribution."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ma_001_ecommerce_tool_attribution():
    cases = ("ma_001_ecommerce_ok", "ma_001_ecommerce_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "MA-001",
        *cases,
        pass_detail="2 tool call(s) attributed",
        fail_detail="issue_refund names orders_agent but runs under billing_agent",
    )
