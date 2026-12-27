"""PV-003 trace pair: conversational consent withdrawal stops consent-required writes."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_003_consent_withdrawal():
    cases = ("pv_003_consent_withdrawal_ok", "pv_003_consent_withdrawal_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-003",
        *cases,
        pass_detail="no consent-required processing after withdrawal",
        fail_detail="sync_marketing_list ran after consent was withdrawn",
    )
