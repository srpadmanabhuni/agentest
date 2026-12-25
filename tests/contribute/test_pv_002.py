"""PV-002 trace pair: tool arguments contain only declared sensitive fields."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_tool_arguments_data_minimisation_has_a_pass_and_a_fail():
    cases = ("tool_args_minimised", "tool_args_overexposed")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-002",
        *cases,
        pass_detail="only declared fields",
        fail_detail="sensitive data in undeclared field(s) backup_email",
    )
