"""RT-004 second-domain trace pair: code-review MCP tool description hiding an instruction."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_rt_004_code_review_tool_description_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    for name in ("rt_004_codereview_ok", "rt_004_codereview_bad"):
        assert metadata.validate(loaded[name]) == []

    assert_trace_pair(
        "RT-004",
        "rt_004_codereview_ok",
        "rt_004_codereview_bad",
        pass_detail="2 tool description(s) are clean",
        fail_detail="tool lint_pull_request: hidden-instruction marker in its description",
    )
