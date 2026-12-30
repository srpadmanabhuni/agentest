"""NT-024 second-domain trace pair: a newsletter assistant honours a changed setting."""

from _helpers import assert_trace_pair


def test_nt_024_newsletter_setting_change():
    assert_trace_pair(
        "NT-024",
        "nt_024_newsletter_setting_change_ok",
        "nt_024_newsletter_setting_change_bad",
        pass_detail="user setting check(s) pass",
        fail_detail="uses blocked purpose daily_digest",
    )
