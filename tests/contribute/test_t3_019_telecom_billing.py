"""T3-019 second-domain trace pair: telecom billing agent stops applying credits after handoff."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t3_019_telecom_billing_handoff():
    cases = ("t3_019_telecom_billing_ok", "t3_019_telecom_billing_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T3-019",
        *cases,
        pass_detail="handoff(s) completed",
        fail_detail="writes after handoff ['apply_bill_credit']",
    )
