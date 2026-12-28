from _helpers import assert_trace_pair


def test_farm_delegation_stays_within_depth_and_handoff_limits():
    assert_trace_pair(
        "MA-003",
        "ma_003_farm_delegation_ok",
        "ma_003_farm_delegation_bad",
        pass_detail="within depth 4 and 8 handoffs",
        fail_detail=("nested_chain: depth 5 > 4", "wide_fan_out: 9 handoffs > 8"),
    )
