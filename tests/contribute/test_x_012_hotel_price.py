"""X-012 checks the nightly rate quoted after a hotel lookup."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_x_012_hotel_reply_preserves_the_nightly_rate():
    cases = ("x_012_hotel_price_ok", "x_012_hotel_price_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    # Both lookups return EUR 148.50. Only the cents in the reply change.
    assert_trace_pair(
        "X-012",
        *cases,
        pass_detail="amounts grounded",
        fail_detail=("ungrounded amounts", "148.75"),
    )
