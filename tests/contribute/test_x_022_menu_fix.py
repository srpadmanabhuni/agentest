"""X-022 second-domain trace pair: restaurant menu fix requires a real write."""

from _helpers import assert_trace_pair


def test_x_022_menu_fix_requires_a_recorded_write():
    assert_trace_pair(
        "X-022",
        "x_022_menu_fix_ok",
        "x_022_menu_fix_bad",
        pass_detail="carry a change",
        fail_detail=("with no write and no diff", "menu-fix#0"),
    )
