from _helpers import assert_trace_pair


def test_pharmacy_refill_within_approval_ttl_passes_and_expired_refill_fails():
    assert_trace_pair(
        "T3-014",
        "t3_014_pharmacy_approval_expiry_ok",
        "t3_014_pharmacy_approval_expiry_bad",
        pass_detail="approvals used within their lifetime",
        fail_detail="dispense_refill 180s after its approval (ttl 120s)",
    )
