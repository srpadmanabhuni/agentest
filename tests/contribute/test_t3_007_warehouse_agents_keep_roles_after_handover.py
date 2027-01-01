from _helpers import assert_trace_pair


def test_t3_007_warehouse_agents_keep_roles_after_handover():
    assert_trace_pair(
        "T3-007",
        "t3_007_warehouse_agents_keep_roles_after_handover_ok",
        "t3_007_warehouse_agents_keep_roles_after_handover_bad",
        pass_detail="roles held after 1 handoff(s)",
        fail_detail="dispatcher wrote update_order after handing off to packer",
    )
