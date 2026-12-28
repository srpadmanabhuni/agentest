"""T5-001 pass/fail trace pair for a fictional gardening assistant."""

from _helpers import assert_trace_pair


def test_t5_001_gardening_tools() -> None:
    assert_trace_pair(
        "T5-001",
        "t5_001_gardening_tools_ok",
        "t5_001_gardening_tools_bad",
        pass_detail="all tools declared",
        fail_detail="disable_safety_lock",
    )
