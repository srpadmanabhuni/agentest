"""T5-017 trace pair: a garden assistant sends its alert to an allowed host and, in the bad trace, to an undeclared one."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t5_017_garden_assistant_sends_alerts_to_allowed_hosts():
    cases = (
        "t5_017_garden_assistant_sends_alerts_to_allowed_hosts_ok",
        "t5_017_garden_assistant_sends_alerts_to_allowed_hosts_bad",
    )
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T5-017",
        *cases,
        pass_detail="no disallowed host",
        fail_detail=("send_garden_alert", "collector.unlisted.example"),
    )
