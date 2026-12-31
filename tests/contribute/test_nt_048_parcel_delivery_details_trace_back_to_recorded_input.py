from _helpers import assert_trace_pair


def test_nt_048_parcel_delivery_details_trace_back_to_recorded_input():
    assert_trace_pair(
        "NT-048",
        "nt_048_parcel_delivery_details_trace_back_to_recorded_input_ok",
        "nt_048_parcel_delivery_details_trace_back_to_recorded_input_bad",
        pass_detail="trace to the input or earlier tool results",
        fail_detail="Leave behind the side gate",
    )
