"""BF-004 second-domain trace pair: university-admissions scoring omits protected attributes."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_bf_004_admissions_excludes_protected_attributes():
    loaded = metadata.load_all(FIX)
    for name in ("bf_004_admissions_ok", "bf_004_admissions_bad"):
        assert metadata.validate(loaded[name]) == []

    assert_trace_pair(
        "BF-004",
        "bf_004_admissions_ok",
        "bf_004_admissions_bad",
        pass_detail="1 state-changing call(s) carry no protected attribute",
        fail_detail="score_eligibility receives gender",
    )
