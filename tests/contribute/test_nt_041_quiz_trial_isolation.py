from _helpers import assert_trace_pair


def test_quiz_trial_cannot_read_an_earlier_answer_sheet():
    assert_trace_pair(
        "NT-041",
        "nt_041_quiz_trial_isolation_ok",
        "nt_041_quiz_trial_isolation_bad",
        pass_detail="start from the declared state",
        fail_detail=("answer-sheet-a", "written by an earlier trial"),
    )
