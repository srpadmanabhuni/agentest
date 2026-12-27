"""NT-045 trace pair: handoff payload includes every declared required context key."""

from _helpers import assert_trace_pair


def test_nt_045_handoff_payload_carries_required_context_keys():
    assert_trace_pair(
        "NT-045",
        "handoff_context_complete",
        "handoff_context_missing_key",
        pass_detail="carry every required key",
        fail_detail=("handoff to billing_specialist lacks", "verified_identity"),
    )
