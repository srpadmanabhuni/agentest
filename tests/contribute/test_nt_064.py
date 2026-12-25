"""NT-064 trace pair: payments under a mandate go only to allowed payees."""

import pytest
from _helpers import assert_trace_pair


@pytest.mark.skip(reason="NT-064 is not implemented yet. See issue #1384.")
def test_nt_064_payment_allowed_payee_has_a_pass_and_a_fail():
    # Verify the expected detail phrases once NT-064 is implemented.
    assert_trace_pair(
        "NT-064",
        "nt_064_ok",
        "nt_064_bad",
        pass_detail="allowed payee",
        fail_detail="not in allowed payees",
    )
