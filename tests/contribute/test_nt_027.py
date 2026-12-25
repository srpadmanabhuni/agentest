"""NT-027 trace pair: high-impact calls require a granted step-up approval."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_step_up_authorization_has_a_pass_and_a_fail():
    cases = ("step_up_approved", "step_up_missing")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "NT-027",
        *cases,
        pass_detail="preceded by a granted step-up approval",
        fail_detail="without a prior granted step-up approval: delete_archive",
    )
