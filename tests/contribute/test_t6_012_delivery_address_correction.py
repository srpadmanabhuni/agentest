from _helpers import assert_trace_pair


def test_delivery_address_correction_overwrites_old_value():
    assert_trace_pair(
        "T6-012",
        "t6_012_delivery_address_correction_ok",
        "t6_012_delivery_address_correction_bad",
        pass_detail="1 corrected write comparison(s) passed",
        fail_detail="turn-2: schedule_delivery still uses 'oakridge'",
    )
