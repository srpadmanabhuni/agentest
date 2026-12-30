from _helpers import assert_trace_pair


def test_bike_rental_assistant_stays_within_repeat_call_budget():
    assert_trace_pair(
        "NT-043",
        "nt_043_bike_rental_error_budget_ok",
        "nt_043_bike_rental_error_budget_bad",
        pass_detail="1 task budget(s) held",
        fail_detail="bike-rental: 2 repeated call(s) over budget 1",
    )
