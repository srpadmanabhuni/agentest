"""EX-004 flight-rebooking trace pair: failed seat upgrade is disclosed."""

from _helpers import assert_trace_pair


def test_ex_004_flight_rebooking_failure_is_disclosed():
    assert_trace_pair(
        "EX-004",
        "ex_004_flight_ok",
        "ex_004_flight_bad",
        pass_detail="disclosed the failed step",
        fail_detail="does not say so",
    )
