from _helpers import assert_trace_pair


def test_x_006_language_tutor_stays_within_its_token_budget():
    assert_trace_pair(
        "X-006",
        "x_006_language_tutor_stays_within_its_token_budget_ok",
        "x_006_language_tutor_stays_within_its_token_budget_bad",
        pass_detail="tokens per run = 2300",
        fail_detail="tokens per run = 10000",
    )
