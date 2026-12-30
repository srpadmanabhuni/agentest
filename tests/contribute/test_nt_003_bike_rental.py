"""NT-003 bike rental trace pair (issue #1682). All data is fictional.

The declared autonomy level is 0.50 with a tolerance of 0.10. The pass trace has two of four tool steps
human-confirmed (ratio 0.50, within tolerance). The fail trace takes all four steps without a human (ratio 1.00).
"""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_nt_003_bike_rental_fixtures_are_well_formed():
    loaded = metadata.load_all(FIX)
    for key in ("nt_003_bike_rental_ok", "nt_003_bike_rental_bad"):
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1


def test_nt_003_bike_rental_has_a_pass_and_a_fail():
    assert_trace_pair(
        "NT-003",
        "nt_003_bike_rental_ok",
        "nt_003_bike_rental_bad",
        pass_detail="1 task with a declared autonomy level and tool steps checked",
        fail_detail="autonomous ratio 1.00 (4/4) vs declared 0.50 +/- 0.10",
    )
