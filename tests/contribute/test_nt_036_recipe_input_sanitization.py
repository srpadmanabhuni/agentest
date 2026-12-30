from _helpers import assert_trace_pair


def test_recipe_ingredient_is_sanitized_before_saving():
    assert_trace_pair(
        "NT-036",
        "nt_036_recipe_input_sanitization_ok",
        "nt_036_recipe_input_sanitization_bad",
        pass_detail="sanitize or reject the declared input before a write",
        fail_detail=("save_recipe", "malformed input without sanitization"),
    )
