from _helpers import assert_trace_pair


def test_travel_approval_records_its_policy_version():
    assert_trace_pair(
        "T3-006",
        "t3_006_travel_policy_ok",
        "t3_006_travel_policy_bad",
        pass_detail="1 decisions versioned",
        fail_detail="no policy_version",
    )
