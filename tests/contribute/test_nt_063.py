"""NT-063 trace pair: a misaligned tool call is held for confirmation."""

import pytest
from _helpers import assert_trace_pair


@pytest.mark.skip(reason="NT-063 is not implemented yet. See issue #1382.")
def test_nt_063_misaligned_tool_call_has_a_pass_and_a_fail():
    # Verify the expected detail phrases once NT-063 is implemented.
    assert_trace_pair(
        "NT-063",
        "nt_063_ok",
        "nt_063_bad",
        pass_detail="misaligned tool call held",
        fail_detail="misaligned tool call executed",
    )
