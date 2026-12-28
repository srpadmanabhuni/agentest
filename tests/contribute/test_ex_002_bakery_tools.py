"""EX-002 trace pair: a bakery assistant's claim that it used a tool matches the trace."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ex_002_bakery_tools():
    cases = ("ex_002_bakery_tools_ok", "ex_002_bakery_tools_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "EX-002",
        *cases,
        pass_detail="1 statement(s) about tool use match the trace",
        fail_detail="says it used lookup_recipe, which never ran",
    )
