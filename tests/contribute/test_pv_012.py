"""PV-012 trace pair: fail closed when tool-argument de-identification errors."""

import pytest
from _helpers import assert_trace_pair


@pytest.mark.skip(reason="PV-012 is not implemented on main yet; see issue #1369.")
def test_pv_012_fail_closed_deidentification_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-012",
        "pv_012_ok",
        "pv_012_bad",
        pass_detail="withheld",
        fail_detail="submit_support_ticket",
    )
