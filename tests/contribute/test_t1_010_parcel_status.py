"""T1-010 second-domain trace pair: parcel delivery status values stay inside the schema enum."""

from _helpers import assert_trace_pair


def test_t1_010_parcel_status_values():
    assert_trace_pair(
        "T1-010",
        "t1_010_parcel_status_ok",
        "t1_010_parcel_status_bad",
        pass_detail="enums respected",
        fail_detail="almost-there",
    )
