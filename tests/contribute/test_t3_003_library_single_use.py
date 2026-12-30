from _helpers import assert_trace_pair


def test_t3_003_library_single_use():
    assert_trace_pair(
        "T3-003",
        "t3_003_library_single_use_ok",
        "t3_003_library_single_use_bad",
        pass_detail="approvals scoped / not replayed",
        fail_detail="outside approved targets",
    )
