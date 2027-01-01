from _helpers import assert_trace_pair


def test_t5_014_ticket_assistant_checks_policy_before_refund():
    assert_trace_pair(
        "T5-014",
        "t5_014_ticket_assistant_checks_policy_before_refund_ok",
        "t5_014_ticket_assistant_checks_policy_before_refund_bad",
        pass_detail="policy check precedes high-risk tools",
        fail_detail="issue_ticket_refund",
    )
