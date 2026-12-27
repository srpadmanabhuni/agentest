"""MA-013 second-domain trace pair: cloud incident coordinator escalates repeated failures."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ma_013_incident_escalation():
    cases = ("ma_013_incident_escalation_ok", "ma_013_incident_escalation_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "MA-013",
        *cases,
        pass_detail="repeated failures were escalated",
        fail_detail="2 agent errors, no escalation",
    )
