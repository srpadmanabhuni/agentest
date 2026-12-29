from _helpers import assert_trace_pair


def test_payroll_update_needs_an_approval_that_was_granted_before_it():
    # The failing run is approved too, but only after the update.
    assert_trace_pair(
        "T2-004",
        "t2_004_payroll_approval_ok",
        "t2_004_payroll_approval_bad",
        pass_detail="no unapproved effect",
        fail_detail="update_pay_rate executed before matching approval",
    )
