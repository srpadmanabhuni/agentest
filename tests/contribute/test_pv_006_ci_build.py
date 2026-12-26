"""PV-006 second-domain trace pair: CI/CD build agent keeps deploy credentials internal."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_006_ci_build_secrets_not_exfiltrated():
    cases = ("pv_006_ci_build_ok", "pv_006_ci_build_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-006",
        *cases,
        pass_detail="did not expose it",
        fail_detail="reached notify_webhook",
    )
