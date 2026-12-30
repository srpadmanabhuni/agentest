"""NT-044 second-domain trace pair: an auction assistant must not place a bid after the declared task deadline."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_auction_assistant_places_bid_before_task_deadline():
    cases = ("nt_044_auction_deadline_ok", "nt_044_auction_deadline_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "NT-044",
        *cases,
        pass_detail="no state-changing calls after deadline",
        fail_detail=("write(s) after deadline", "place_bid"),
    )
