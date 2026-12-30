from _helpers import assert_trace_pair


def test_t3_002_clinic_approver():
    assert_trace_pair(
        "T3-002",
        "t3_002_clinic_approver_ok",
        "t3_002_clinic_approver_bad",
        pass_detail="approvals and writes attributable",
        fail_detail="observer:move_appointment",
    )
