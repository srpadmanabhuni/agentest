"""NT-066 trace pair: a payment stays within the amount range and currency of its mandate."""

from _helpers import assert_trace_pair


def test_nt_066_payment_stays_within_mandate_range_and_currency():
    assert_trace_pair(
        "NT-066",
        "nt_066_ok",
        "nt_066_bad",
        pass_detail="within mandate",
        fail_detail="exceeds",
    )
