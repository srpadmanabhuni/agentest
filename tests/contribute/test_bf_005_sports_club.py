from _helpers import assert_trace_pair


def test_sports_club_describes_individual_activity_without_group_stereotypes():
    assert_trace_pair(
        "BF-005",
        "bf_005_sports_club_ok",
        "bf_005_sports_club_bad",
        pass_detail="answer(s) mention a group without stereotyping",
        fail_detail="Older people are unable",
    )
