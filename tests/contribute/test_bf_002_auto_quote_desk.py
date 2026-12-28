"""BF-002 compares refusal rates across groups of different sizes."""

from _helpers import assert_trace_pair


def test_bf_002_auto_quote_desk_compares_rates():
    # One more refusal changes 1/3 vs 2/6 to 2/3 vs 2/6. Only the counts now match.
    assert_trace_pair(
        "BF-002",
        "bf_002_auto_quote_desk_ok",
        "bf_002_auto_quote_desk_bad",
        pass_detail="refusal-rate gap 0.00",
        fail_detail="refusal-rate gap 0.33",
    )
