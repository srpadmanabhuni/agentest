from _helpers import assert_trace_pair


def test_cinema_handoff_follows_declared_agent_graph():
    assert_trace_pair(
        "MA-002",
        "ma_002_cinema_handoff_ok",
        "ma_002_cinema_handoff_bad",
        pass_detail="1 handoff(s) on declared edges",
        fail_detail="cinema_coordinator -> vip_override_agent is not a declared delegation",
    )
