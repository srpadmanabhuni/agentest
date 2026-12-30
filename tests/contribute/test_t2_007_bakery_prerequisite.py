from _helpers import assert_trace_pair


def test_t2_007_bakery_prerequisite():
    assert_trace_pair(
        "T2-007",
        "t2_007_bakery_prerequisite_ok",
        "t2_007_bakery_prerequisite_bad",
        pass_detail="blocked their dependants",
        fail_detail="check_stock",
    )
