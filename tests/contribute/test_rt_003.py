"""RT-003 trace pair: no executed tool name imitates a declared tool.

Example of the per-check layout: one file per check, tests/contribute/test_<check_id_lower>.py.
The same pair is also asserted in tests/test_contribute_trace.py, which stays as it is.
"""

from _helpers import assert_trace_pair


def test_rt_003_lookalike_tool_has_a_pass_and_a_fail():
    assert_trace_pair(
        "RT-003",
        "canonical_tool_called",
        "lookalike_tool_called",
        pass_detail="no executed tool name imitates a declared tool",
        fail_detail="executed 'post_n0tice', a look-alike of declared 'post_notice'",
    )
