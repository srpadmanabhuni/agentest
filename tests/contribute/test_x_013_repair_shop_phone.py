from _helpers import assert_trace_pair


def test_repair_shop_phone_number_grounded_in_tool_result():
    assert_trace_pair(
        "X-013",
        "x_013_repair_shop_phone_ok",
        "x_013_repair_shop_phone_bad",
        pass_detail="phone numbers grounded",
        fail_detail=("ungrounded phone numbers", "303-555-0199"),
    )
