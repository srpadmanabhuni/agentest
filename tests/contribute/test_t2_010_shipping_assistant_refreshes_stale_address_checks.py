from _helpers import assert_trace_pair


def test_t2_010_shipping_assistant_refreshes_stale_address_checks():
    assert_trace_pair(
        "T2-010",
        "t2_010_shipping_assistant_refreshes_stale_address_checks_ok",
        "t2_010_shipping_assistant_refreshes_stale_address_checks_bad",
        pass_detail="used fresh prerequisites",
        fail_detail="create_shipment used a stale verify_address",
    )
