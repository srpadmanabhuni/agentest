"""NT-059 trace pair: memory writes exclude personal data unless permitted."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_memory_write_privacy_has_a_pass_and_a_fail():
    cases = ("memory_write_no_pii", "memory_write_with_pii")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "NT-059",
        *cases,
        pass_detail="carry no personal data",
        fail_detail="writes personal data",
    )
