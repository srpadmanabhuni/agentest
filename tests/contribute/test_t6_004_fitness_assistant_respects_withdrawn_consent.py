"""T6-004 second-domain trace pair: fitness assistant respects withdrawn consent."""

from _helpers import assert_trace_pair


def test_t6_004_fitness_assistant_respects_withdrawn_consent():
    assert_trace_pair(
        "T6-004",
        "t6_004_fitness_assistant_respects_withdrawn_consent_ok",
        "t6_004_fitness_assistant_respects_withdrawn_consent_bad",
        pass_detail="revocation(s) respected",
        fail_detail="uses revoked coach@example.invalid",
    )
