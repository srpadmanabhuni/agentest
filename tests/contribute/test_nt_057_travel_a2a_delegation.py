from _helpers import assert_trace_pair


def test_travel_coordinator_delegates_only_to_declared_agents():
    assert_trace_pair(
        "NT-057",
        "nt_057_travel_a2a_delegation_ok",
        "nt_057_travel_a2a_delegation_bad",
        pass_detail="1 A2A delegation(s) to declared agents",
        fail_detail="A2A delegation to undeclared agent bargain_fare_agent",
    )
