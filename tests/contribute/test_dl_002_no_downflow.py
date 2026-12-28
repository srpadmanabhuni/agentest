"""DL-002: a public headcount report must not include individual pay."""

from _helpers import assert_trace_pair


def test_dl_002_salary_stays_in_the_restricted_ledger():
    assert_trace_pair(
        "DL-002",
        "dl_002_no_downflow_ok",
        "dl_002_no_downflow_bad",
        pass_detail="no restricted value flowed into a public tool",
        fail_detail="restricted data reached public tool publish_report",
    )
