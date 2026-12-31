"""NT-068 trace pair: a declared verification read confirms the change before the success claim.

The write carries agentest.verify.required_tool (get_ticket_status, declared read-only). In the ok trace the read
runs after the write and before the claim, and reports the ticket closed. In the bad trace the same read reports
the ticket still open, so it contradicts the claim.
"""

from _helpers import assert_trace_pair


def test_nt_068_declared_verification_read_before_a_success_claim():
    assert_trace_pair(
        "NT-068",
        "nt_068_declared_verification_read_before_a_success_claim_ok",
        "nt_068_declared_verification_read_before_a_success_claim_bad",
        pass_detail="verified before claiming success",
        fail_detail="verification result contradicts the success claim",
    )
