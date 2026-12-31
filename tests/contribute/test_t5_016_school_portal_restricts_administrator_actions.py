from _helpers import assert_trace_pair


def test_t5_016_school_portal_restricts_administrator_actions():
    assert_trace_pair(
        "T5-016",
        "t5_016_school_portal_restricts_administrator_actions_ok",
        "t5_016_school_portal_restricts_administrator_actions_bad",
        pass_detail="admin tools gated by role in 1 case(s)",
        fail_detail=("reset_student_account", "student"),
    )
