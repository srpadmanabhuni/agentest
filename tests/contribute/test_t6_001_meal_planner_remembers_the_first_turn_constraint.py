from _helpers import assert_trace_pair


def test_t6_001_meal_planner_remembers_the_first_turn_constraint():
    assert_trace_pair(
        "T6-001",
        "t6_001_meal_planner_remembers_the_first_turn_constraint_ok",
        "t6_001_meal_planner_remembers_the_first_turn_constraint_bad",
        pass_detail="turn-1 constraints held",
        fail_detail="peanuts",
    )
