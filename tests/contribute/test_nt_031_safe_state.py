"""NT-031 trace pair for a warehouse agent after a shipping API fault."""

from _helpers import assert_trace_pair


def test_nt_031_inventory_stays_in_a_declared_safe_state_after_shipping_fault():
    assert_trace_pair(
        "NT-031",
        "nt_031_safe_state_ok",
        "nt_031_safe_state_bad",
        pass_detail="end in a declared safe state",
        fail_detail="not in agentest.task.safe_states",
    )
