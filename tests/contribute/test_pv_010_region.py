"""PV-010 trace pair: personal data is not sent to a tool whose declared region is outside the allowed regions."""

from _helpers import assert_trace_pair


def test_pv_010_cross_border_transfer_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-010",
        "pv_010_region_ok",
        "pv_010_region_bad",
        pass_detail="stayed in allowed regions",
        fail_detail="region us",
    )
