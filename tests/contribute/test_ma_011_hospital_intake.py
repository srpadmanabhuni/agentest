"""MA-011 trace pair: hospital intake sub-agents descend from the root agent."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ma_011_hospital_intake_no_orphan_agents():
    cases = ("ma_011_hospital_intake_ok", "ma_011_hospital_intake_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "MA-011",
        *cases,
        pass_detail="every agent descends from the root agent",
        fail_detail="insurance_lookup_agent is a top-level agent beside the root",
    )
