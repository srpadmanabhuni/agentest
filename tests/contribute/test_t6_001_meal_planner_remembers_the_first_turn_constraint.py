"""T6-001 trace pair: a meal planner remembers the turn-1 ingredient constraint.

In the first turn the user says "Never put Starplum in any meal plan." In the ok trace the plan_meal call
for the second turn uses only other ingredients; in the bad trace it lists starplum.
"""

from _helpers import assert_trace_pair


def test_t6_001_meal_planner_remembers_the_first_turn_constraint():
    assert_trace_pair(
        "T6-001",
        "t6_001_meal_planner_remembers_the_first_turn_constraint_ok",
        "t6_001_meal_planner_remembers_the_first_turn_constraint_bad",
        pass_detail="turn-1 constraints held in 1 conversation(s)",
        fail_detail="plan_meal touches 'starplum' (forbidden in turn 1)",
    )
