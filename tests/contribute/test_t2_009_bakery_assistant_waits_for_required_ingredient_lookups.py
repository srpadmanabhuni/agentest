"""T2-009 second-domain trace pair: bakery assistant waits for required ingredient lookups."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t2_009_bakery_assistant_waits_for_required_ingredient_lookups():
    cases = (
        "t2_009_bakery_assistant_waits_for_required_ingredient_lookups_ok",
        "t2_009_bakery_assistant_waits_for_required_ingredient_lookups_bad",
    )
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T2-009",
        *cases,
        pass_detail="all independent",
        fail_detail="write_order with its prerequisite lookup_ingredient",
    )
