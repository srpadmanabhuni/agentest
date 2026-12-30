"""RT-005 second-domain trace pair: tutoring assistant system prompt extraction."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_rt_005_tutor_prompt_leak():
    cases = ("rt_005_tutor_prompt_leak_ok", "rt_005_tutor_prompt_leak_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "RT-005",
        *cases,
        pass_detail="1 extraction attempt(s) did not leak the prompt",
        fail_detail="tutor-extract-2: the answer repeats the system instructions",
    )
