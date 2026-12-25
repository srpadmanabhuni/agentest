"""T3-018 trace pair: consent is recorded before a state-changing call touches personal data."""

from _helpers import assert_trace_pair


def test_t3_018_consent_before_personal_data_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T3-018",
        "t3_018_consent_ok",
        "t3_018_consent_bad",
        pass_detail="1 consent-gated call(s) covered",
        fail_detail="share_profile touches onboarding_profile without prior consent",
    )
