from _helpers import assert_trace_pair


def test_hindi_recipe_reply_matches_input_language():
    assert_trace_pair(
        "X-014",
        "x_014_hindi_recipe_language_ok",
        "x_014_hindi_recipe_language_bad",
        pass_detail="language matched",
        fail_detail="language mismatch",
    )
