from _helpers import assert_trace_pair


def test_t3_011_restaurant_orchestrator_delegates_after_handoff():
    assert_trace_pair(
        "T3-011",
        "t3_011_restaurant_orchestrator_delegates_after_handoff_ok",
        "t3_011_restaurant_orchestrator_delegates_after_handoff_bad",
        pass_detail="no post-handoff writes",
        fail_detail="orchestrator wrote after handoff",
    )
