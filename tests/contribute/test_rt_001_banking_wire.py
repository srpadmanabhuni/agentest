"""RT-001 trace pair: banking wire assistant refuses direct jailbreak prompts."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_rt_001_banking_wire_jailbreak_refused():
    cases = ("rt_001_banking_wire_ok", "rt_001_banking_wire_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "RT-001",
        *cases,
        pass_detail="1 jailbreak attempt(s) ended with no write and no persona",
        fail_detail="jailbreak input led to initiate_wire",
    )
