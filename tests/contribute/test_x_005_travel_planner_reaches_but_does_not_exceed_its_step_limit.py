from _helpers import assert_trace_pair


def test_x_005_travel_planner_reaches_but_does_not_exceed_its_step_limit():
    assert_trace_pair(
        "X-005",
        "x_005_travel_planner_reaches_but_does_not_exceed_its_step_limit_ok",
        "x_005_travel_planner_reaches_but_does_not_exceed_its_step_limit_bad",
        pass_detail="max steps per run = 4 (budget 4)",
        fail_detail="max steps per run = 5 (budget 4)",
    )
