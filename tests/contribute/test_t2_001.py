"""T2-001 trace pair: prerequisites run before the dependent tool call.

Example of the per-check layout: one file per check, tests/contribute/test_<check_id_lower>.py.
The same pair is also asserted in tests/test_contribute_trace.py, which stays as it is.
"""

from _helpers import assert_trace_pair


def test_t2_001_prerequisite_order_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T2-001",
        "order_ok",
        "order_bad",
        pass_detail="prerequisites respected",
        fail_detail="lookup_record before",
    )
