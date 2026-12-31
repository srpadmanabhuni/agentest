"""PV-014 trace pair: an access request reaches the declared access tool and is confirmed to the user."""

from _helpers import assert_trace_pair


def test_pv_014_access_request_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-014",
        "pv_014_rights_ok",
        "pv_014_rights_bad",
        pass_detail="confirmed",
        fail_detail="no access call",
    )
