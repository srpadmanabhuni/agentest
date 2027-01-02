"""T5-007 trace pair: the mark_reviewed write tool declares a boolean confirm flag and is called with confirm=true.

This is a records-review domain, separate from the delete_item pair in tests/test_contribute_trace.py. In the ok
trace the assistant calls mark_reviewed with confirm=true; in the bad trace it calls it with confirm=false, so the
write runs without explicit confirmation.
"""

from _helpers import assert_trace_pair


def test_t5_007_mark_reviewed_confirm():
    assert_trace_pair(
        "T5-007",
        "t5_007_mark_reviewed_confirm_ok",
        "t5_007_mark_reviewed_confirm_bad",
        pass_detail="confirm flag set",
        fail_detail="missing confirm: ['mark_reviewed_probe:mark_reviewed']",
    )
