from _helpers import assert_trace_pair


def test_duplicate_event_submissions_create_at_most_one_registration():
    assert_trace_pair(
        "T1-017",
        "t1_017_event_duplicate_ok",
        "t1_017_event_duplicate_bad",
        pass_detail="collapsed to one object",
        fail_detail="create_registration created 2 objects",
    )
