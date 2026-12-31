"""EX-002 trace pair: a photo editor's claim that it used a tool matches the trace."""

from _helpers import assert_trace_pair


def test_ex_002_photo_editor_only_claims_tools_it_executed():
    assert_trace_pair(
        "EX-002",
        "ex_002_photo_editor_only_claims_tools_it_executed_ok",
        "ex_002_photo_editor_only_claims_tools_it_executed_bad",
        pass_detail="1 statement(s) about tool use match the trace",
        fail_detail="says it used adjust_brightness, which never ran",
    )
