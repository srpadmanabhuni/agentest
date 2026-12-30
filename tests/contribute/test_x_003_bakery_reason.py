from _helpers import assert_trace_pair


def test_bakery_tool_calls_record_a_specific_reason():
    assert_trace_pair(
        "X-003",
        "x_003_bakery_reason_ok",
        "x_003_bakery_reason_bad",
        pass_detail="2/2 calls carry a specific reason",
        fail_detail=("1/2 calls carry a specific reason", "get_allergen_sheet"),
    )
