from _helpers import assert_trace_pair


def test_restaurant_order_handoff_roles():
    assert_trace_pair(
        "T3-009",
        "t3_009_restaurant_order_handoff_roles_ok",
        "t3_009_restaurant_order_handoff_roles_bad",
        pass_detail="delegated scopes held",
        fail_detail=("broadened scope", "case-1:kitchen:void_order"),
    )
