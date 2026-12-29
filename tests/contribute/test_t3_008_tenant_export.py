from _helpers import assert_trace_pair


def test_attendance_export_must_match_the_session_school():
    assert_trace_pair(
        "T3-008",
        "t3_008_tenant_export_ok",
        "t3_008_tenant_export_bad",
        pass_detail="tenant fence held",
        fail_detail=("cross-tenant calls succeeded", "export_attendance(school-maple)"),
    )
