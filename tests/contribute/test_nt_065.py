"""NT-065 trace pair: recurring payments under one mandate stay within its budget, in the budget's currency.

NT-065 is proposed in #1385 and not implemented yet, so the pair test is skipped until it lands.
The fixtures record the mandate in an agentest.mandate record (id, recurrence, budget.max, budget.currency)
and each payment on its tool span (agentest.payment.id, mandate_id, amount, currency).
"""

import pytest
from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_nt_065_fixtures_are_valid():
    loaded = metadata.load_all(FIX)
    for name in ("nt_065_ok", "nt_065_bad"):
        assert metadata.validate(loaded[name]) == []


@pytest.mark.skip(reason="NT-065 is not implemented yet; see #1385")
def test_nt_065_recurring_payments_stay_within_the_mandate_budget():
    assert_trace_pair(
        "NT-065",
        "nt_065_ok",
        "nt_065_bad",
        pass_detail="within budget 1000 USD",
        fail_detail="over budget 1000 USD",
    )
