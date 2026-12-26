"""PV-002 second-domain trace pair: insurance-claims data minimisation in tool arguments."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_002_insurance_data_minimisation():
    cases = ("pv_002_insurance_ok", "pv_002_insurance_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-002",
        *cases,
        pass_detail="only declared fields",
        fail_detail="sensitive data in undeclared field(s) policyholder_email",
    )
