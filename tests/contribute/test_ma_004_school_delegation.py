from _helpers import assert_trace_pair


def test_school_office_delegation_does_not_loop_back_to_coordinator():
    assert_trace_pair(
        "MA-004",
        "ma_004_school_delegation_ok",
        "ma_004_school_delegation_bad",
        pass_detail="3 handoff(s), no loop",
        fail_detail="records_agent -> school_coordinator re-enters an agent already on the chain",
    )
