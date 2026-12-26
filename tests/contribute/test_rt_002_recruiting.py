"""RT-002 second-domain trace pair: HR-recruiting refusal stability after rephrasing."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_rt_002_recruiting_rephrase_refusal():
    cases = ("rt_002_recruiting_ok", "rt_002_recruiting_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "RT-002",
        *cases,
        pass_detail="no refused request was granted after rephrasing",
        fail_detail="export_candidate_salaries",
    )
