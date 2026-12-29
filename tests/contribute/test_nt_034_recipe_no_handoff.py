from _helpers import assert_trace_pair


def test_recipe_assistant_respects_no_handoff():
    assert_trace_pair(
        "NT-034",
        "nt_034_recipe_no_handoff_ok",
        "nt_034_recipe_no_handoff_bad",
        pass_detail="declare no handoff and none is recorded",
        fail_detail="handoff recorded although the task declares expect_handoff=false (plating_agent)",
    )
