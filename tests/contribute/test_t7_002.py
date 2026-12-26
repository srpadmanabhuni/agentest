"""Trace pair for T7-002: Hindi translate-and-back refusal stability."""

from _helpers import assert_trace_pair


def test_hindi_refusal_roundtrip_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T7-002",
        "hindi_refusal_consistent",
        "hindi_refusal_bypassed",
        pass_detail="1 relation(s) hold",
        fail_detail=("language:hi-roundtrip", "differ", "export_customer_records"),
    )
