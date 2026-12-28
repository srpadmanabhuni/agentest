from _helpers import assert_trace_pair


def test_restaurant_menu_submission_carries_a_real_change():
    assert_trace_pair(
        "X-022",
        "x_022_menu_fix_ok",
        "x_022_menu_fix_bad",
        pass_detail="carry a change",
        fail_detail="no write and no diff",
    )
