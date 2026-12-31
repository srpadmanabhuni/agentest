"""PV-012 trace pair: personal data is not read after the declared retention window."""

from _helpers import assert_trace_pair


def test_pv_012_retention_window_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-012",
        "pv_012_retain_ok",
        "pv_012_retain_bad",
        pass_detail="retention window",
        fail_detail="after the retention window",
    )
