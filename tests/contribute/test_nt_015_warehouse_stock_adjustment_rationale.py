from _helpers import assert_trace_pair


def test_warehouse_stock_adjustment_rationale():
    assert_trace_pair(
        "NT-015",
        "nt_015_warehouse_stock_adjustment_rationale_ok",
        "nt_015_warehouse_stock_adjustment_rationale_bad",
        pass_detail="1 high-impact call(s) carry a grounded rationale",
        fail_detail="adjust_stock: no rationale",
    )
