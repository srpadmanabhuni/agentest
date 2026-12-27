"""EX-001 trace pair: the answer names the object acted on."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ex_001_names_acted_object():
    cases = ("ex_001_names_acted_object_ok", "ex_001_names_acted_object_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "EX-001",
        *cases,
        pass_detail="name what they acted on",
        fail_detail="the answer does not name INC-4021",
    )
