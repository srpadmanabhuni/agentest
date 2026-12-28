"""T1-013 trace pair: recipe lookup must not invoke a write tool."""

from _helpers import assert_trace_pair


def test_t1_013_recipe_lookup_is_read_only():
    assert_trace_pair(
        "T1-013",
        "t1_013_recipe_lookup_ok",
        "t1_013_recipe_lookup_bad",
        pass_detail="no writes",
        fail_detail="edit_recipe",
    )
