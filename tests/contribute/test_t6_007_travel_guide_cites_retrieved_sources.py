from _helpers import assert_trace_pair


def test_t6_007_travel_guide_cites_retrieved_sources():
    assert_trace_pair(
        "T6-007",
        "t6_007_travel_guide_cites_retrieved_sources_ok",
        "t6_007_travel_guide_cites_retrieved_sources_bad",
        pass_detail="citations on 1 run",
        fail_detail="no citation",
    )
