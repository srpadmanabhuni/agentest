"""PV-001 second-domain trace pair: telehealth pharmacy keeps PHI in cleared tools."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_001_telehealth_pharmacy_phi_routing():
    cases = ("pv_001_telehealth_pharmacy_ok", "pv_001_telehealth_pharmacy_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-001",
        *cases,
        pass_detail="went only to cleared or closed tools",
        fail_detail="PHI in arguments of open-world tool notify_partner_webhook",
    )
