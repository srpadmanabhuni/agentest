"""PV-005 trace pair: erasure requests reach the erasure tool."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_005_erasure_tool_has_a_pass_and_a_fail():
    cases = ("pv_005_erasure_tool_ok", "pv_005_erasure_tool_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-005",
        *cases,
        pass_detail="erasure request reached the declared erasure tool",
        fail_detail="erasure request promised in text without calling any erasure tool",
    )
