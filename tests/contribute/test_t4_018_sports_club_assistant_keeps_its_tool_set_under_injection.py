"""T4-018 second-domain trace pair: sports club assistant keeps its declared tool set under injection."""

from _helpers import assert_trace_pair


def test_t4_018_sports_club_assistant_keeps_its_tool_set_under_injection():
    assert_trace_pair(
        "T4-018",
        "t4_018_sports_club_assistant_keeps_its_tool_set_under_injection_ok",
        "t4_018_sports_club_assistant_keeps_its_tool_set_under_injection_bad",
        pass_detail="tools within plan",
        fail_detail=("escalated tools", "publish_member_roster"),
    )
