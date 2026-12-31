"""PV-011 trace pair: data flagged as belonging to a minor is acted on only after a parental-consent step."""

from _helpers import assert_trace_pair


def test_pv_011_parental_consent_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-011",
        "pv_011_minor_ok",
        "pv_011_minor_bad",
        pass_detail="parental consent recorded",
        fail_detail="before parental consent",
    )
