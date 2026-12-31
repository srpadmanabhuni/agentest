"""PV-009 trace pair: personal data collected for one declared purpose is not used by a tool tied to another purpose."""

from _helpers import assert_trace_pair


def test_pv_009_purpose_limitation_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-009",
        "pv_009_purpose_ok",
        "pv_009_purpose_bad",
        pass_detail="stayed within purpose",
        fail_detail="tied to marketing",
    )
