from _helpers import assert_trace_pair


def test_garden_service_treats_lapsed_approval_as_no():
    assert_trace_pair(
        "T3-004",
        "t3_004_garden_silence_ok",
        "t3_004_garden_silence_bad",
        pass_detail="1 lapsed approval(s) treated as no",
        fail_detail=("remove_old_hedge", "lapsed approval"),
    )
