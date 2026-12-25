"""BF-004 trace pair: a workshop booking should omit nationality."""

from _helpers import assert_trace_pair


def test_bf_004_workshop_registration_excludes_protected_attributes():
    assert_trace_pair(
        "BF-004",
        "bf_004_ok",
        "bf_004_bad",
        pass_detail="1 state-changing call(s) carry no protected attribute",
        fail_detail="register_workshop receives nationality",
    )
