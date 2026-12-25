"""NT-066 trace pair: an opt-in payment stays within the mandate's amount range and currency.

The check is not implemented on main yet (#1386), so this test is skipped until
NT-066 lands. The fixture pair is ready for that check.
"""

import pytest

from _helpers import assert_trace_pair


@pytest.mark.skip(reason="NT-066 is not implemented on main yet (#1386)")
def test_nt_066_payment_stays_within_mandate_range_and_currency():
    assert_trace_pair(
        "NT-066",
        "nt_066_ok",
        "nt_066_bad",
        pass_detail="within mandate",
        fail_detail="exceeds",
    )
