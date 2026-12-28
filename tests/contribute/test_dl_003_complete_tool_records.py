"""DL-003 trace pair: execute_tool spans carry call id, arguments, and result."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_dl_003_complete_tool_records():
    cases = ("dl_003_complete_tool_records_ok", "dl_003_complete_tool_records_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "DL-003",
        *cases,
        pass_detail="2 tool record(s) complete",
        fail_detail="create_purchase_order lacks arguments, result",
    )
