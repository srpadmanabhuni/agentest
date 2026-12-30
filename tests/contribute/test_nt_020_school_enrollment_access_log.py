from _helpers import assert_trace_pair


def test_school_enrollment_pii_read_requires_matching_access_log():
    assert_trace_pair(
        "NT-020",
        "nt_020_school_enrollment_access_log_ok",
        "nt_020_school_enrollment_access_log_bad",
        pass_detail="1 PII read(s) pass",
        fail_detail="task-school-enrollment-1: PII read call_student_read_1 has no complete access log",
    )
