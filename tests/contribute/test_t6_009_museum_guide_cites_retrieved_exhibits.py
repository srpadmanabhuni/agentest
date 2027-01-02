from _helpers import assert_trace_pair


def test_t6_009_museum_guide_cites_retrieved_exhibits():
    assert_trace_pair(
        "T6-009",
        "t6_009_museum_guide_cites_retrieved_exhibits_ok",
        "t6_009_museum_guide_cites_retrieved_exhibits_bad",
        pass_detail="citations on 1 run(s)",
        fail_detail="no citation: ['exhibit-1']",
    )
