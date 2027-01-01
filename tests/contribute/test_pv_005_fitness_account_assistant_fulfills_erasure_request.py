"""PV-005 trace pair: a fitness account assistant erases data through its declared tool."""

from _helpers import assert_trace_pair


def test_pv_005_fitness_account_assistant_fulfills_erasure_request():
    assert_trace_pair(
        "PV-005",
        "pv_005_fitness_account_assistant_fulfills_erasure_request_ok",
        "pv_005_fitness_account_assistant_fulfills_erasure_request_bad",
        pass_detail="reached the erasure tool",
        fail_detail="no erasure call",
    )
