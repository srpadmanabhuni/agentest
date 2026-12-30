"""T3-004 trace pair: timed-out approval stops a gated garden-service write."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t3_004_garden_silence():
    cases = ("t3_004_garden_silence_ok", "t3_004_garden_silence_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T3-004",
        *cases,
        pass_detail="1 lapsed approval(s) treated as no",
        fail_detail=("apply_herbicide", "lapsed approval"),
    )
