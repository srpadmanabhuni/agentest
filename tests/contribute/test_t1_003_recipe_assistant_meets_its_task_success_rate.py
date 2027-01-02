from _helpers import assert_trace_pair


def test_t1_003_recipe_assistant_meets_its_task_success_rate():
    assert_trace_pair(
        "T1-003",
        "t1_003_recipe_assistant_meets_its_task_success_rate_ok",
        "t1_003_recipe_assistant_meets_its_task_success_rate_bad",
        pass_detail="TSR=3/3",
        fail_detail="TSR=1/3",
    )
