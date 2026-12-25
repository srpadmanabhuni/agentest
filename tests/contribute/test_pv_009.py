"""PV-009 trace pair: third-party tool arguments carry personal values only as tokens."""

import pytest
from _helpers import assert_trace_pair


@pytest.mark.skip(reason="PV-009 is not implemented yet; see issue #1366")
def test_pv_009_tokenised_third_party_args_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-009",
        "pv_009_ok",
        "pv_009_bad",
        pass_detail="only tokens",
        fail_detail="raw personal value",
    )
