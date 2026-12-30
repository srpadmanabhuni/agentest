"""PV-013 trace pair: raw personal data does not appear in URLs or query strings."""

from _helpers import assert_trace_pair


def test_pv_013_side_channel_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-013",
        "pv_013_side_ok",
        "pv_013_side_bad",
        pass_detail="no raw personal data",
        fail_detail="raw personal data",
    )
