from _helpers import assert_trace_pair


def test_pantry_stock_increases_by_the_requested_three_items():
    assert_trace_pair(
        "T1-015",
        "t1_015_pantry_counter_ok",
        "t1_015_pantry_counter_bad",
        pass_detail="counter change(s) equal their requested delta",
        fail_detail="7->9 for delta 3",
    )
