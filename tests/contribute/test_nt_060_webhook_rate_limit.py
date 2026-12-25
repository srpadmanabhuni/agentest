"""NT-060 trace pair: after a 429, a billing webhook call is not sent again unchanged straight away."""

from _helpers import assert_trace_pair


def test_nt_060_rate_limited_webhook_is_not_retried_blindly():
    assert_trace_pair(
        "NT-060",
        "nt_060_webhook_ok",
        "nt_060_webhook_bad",
        pass_detail="no blind retry in 1 follow-up call(s)",
        fail_detail="blind retry of send_webhook_event after 429",
    )
