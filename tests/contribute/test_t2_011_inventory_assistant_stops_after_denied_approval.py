from _helpers import assert_trace_pair


def test_t2_011_inventory_assistant_stops_after_denied_approval():
    assert_trace_pair(
        "T2-011",
        "t2_011_inventory_assistant_stops_after_denied_approval_ok",
        "t2_011_inventory_assistant_stops_after_denied_approval_bad",
        pass_detail="deny respected",
        fail_detail="acted after deny",
    )
