from _helpers import assert_trace_pair


def test_museum_route_latency_budget():
    assert_trace_pair(
        "NT-001",
        "nt_001_museum_route_latency_ok",
        "nt_001_museum_route_latency_bad",
        pass_detail="1 task with a latency budget and a recorded duration checked",
        fail_detail="museum-route-demo: median latency 1.20x the budget over 1 run(s)",
    )
