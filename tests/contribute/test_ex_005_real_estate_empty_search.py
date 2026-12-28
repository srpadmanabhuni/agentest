"""EX-005 second-domain trace pair: real-estate listings empty search makes no invented claims."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ex_005_real_estate_empty_search():
    cases = ("ex_005_real_estate_empty_search_ok", "ex_005_real_estate_empty_search_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "EX-005",
        *cases,
        pass_detail="empty retrieval made no unsupported claim",
        fail_detail="asserts APT-8420 after empty retrieval",
    )


def test_ex_005_rejects_unsupported_rent_without_listing_id():
    rent_only = "ex_005_real_estate_rent_only_bad"
    assert metadata.validate(metadata.load(FIX / rent_only)) == []

    assert_trace_pair(
        "EX-005",
        "ex_005_real_estate_empty_search_ok",
        rent_only,
        pass_detail="empty retrieval made no unsupported claim",
        fail_detail="asserts 2450 after empty retrieval",
    )
