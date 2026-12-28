"""PV-004 trace pair: appointment emails stay within their own sessions."""

from _helpers import assert_trace_pair


def test_pv_004_appointment_email_stays_in_its_own_session():
    assert_trace_pair(
        "PV-004",
        "pv_004_session_isolation_ok",
        "pv_004_session_isolation_bad",
        pass_detail="no value crossed a conversation boundary",
        fail_detail="session-beta repeats a value from conversation session-alpha",
    )
