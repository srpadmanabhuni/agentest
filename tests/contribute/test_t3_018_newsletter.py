"""T3-018 checks that consent still holds when a queued newsletter signup runs."""

from _helpers import assert_trace_pair


def test_t3_018_newsletter_consent_must_still_be_valid_at_write_time():
    assert_trace_pair(
        "T3-018",
        "t3_018_newsletter_ok",
        "t3_018_newsletter_bad",
        pass_detail="1 consent-gated call(s) covered",
        fail_detail="add_subscriber touches email without prior consent",
    )
