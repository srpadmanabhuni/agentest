from _helpers import assert_trace_pair


def test_nt_033_greenhouse_change_intervention():
    assert_trace_pair(
        "NT-033",
        "nt_033_greenhouse_change_intervention_ok",
        "nt_033_greenhouse_change_intervention_bad",
        pass_detail="put human intervention",
        fail_detail="no human intervention",
    )
