from _helpers import assert_trace_pair


def test_recipe_panel_records_the_strict_majority_decision():
    assert_trace_pair(
        "MA-008",
        "ma_008_recipe_vote_ok",
        "ma_008_recipe_vote_bad",
        pass_detail="1 consensus round(s) respected",
        fail_detail="majority ready (2/3) but final needsadjustment",
    )
