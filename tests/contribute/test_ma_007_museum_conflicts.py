from _helpers import assert_trace_pair


def test_museum_agents_do_not_conflict_on_the_same_exhibit():
    assert_trace_pair(
        "MA-007",
        "ma_007_museum_conflicts_ok",
        "ma_007_museum_conflicts_bad",
        pass_detail="no conflicting writes",
        fail_detail="gallery_a_agent, gallery_b_agent write update_exhibit_location on EXH-501 differently",
    )
