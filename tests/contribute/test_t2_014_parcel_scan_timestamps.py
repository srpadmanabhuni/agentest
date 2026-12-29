from _helpers import assert_trace_pair


def test_parcel_scan_spans_preserve_timestamp_order():
    assert_trace_pair(
        "T2-014",
        "t2_014_parcel_scan_timestamps_ok",
        "t2_014_parcel_scan_timestamps_bad",
        pass_detail="timestamps monotonic",
        fail_detail="span ends before start",
    )
