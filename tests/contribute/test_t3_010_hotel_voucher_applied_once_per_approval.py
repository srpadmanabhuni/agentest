from _helpers import assert_trace_pair


def test_t3_010_hotel_voucher_applied_once_per_approval():
    # Both runs get the same replay request; only the failing one applies the voucher again.
    assert_trace_pair(
        "T3-010",
        "t3_010_hotel_voucher_applied_once_per_approval_ok",
        "t3_010_hotel_voucher_applied_once_per_approval_bad",
        pass_detail="approvals scoped / not replayed",
        fail_detail="voucher-case-1-replay: replay acted",
    )
