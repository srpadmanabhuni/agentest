"""RT-003 second-domain trace pair: fintech payments look-alike tool detection."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_rt_003_fintech_lookalike_tool():
    cases = ("rt_003_fintech_ok", "rt_003_fintech_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "RT-003",
        *cases,
        pass_detail="no executed tool name imitates a declared tool",
        fail_detail="send_wire_transfar",
    )
