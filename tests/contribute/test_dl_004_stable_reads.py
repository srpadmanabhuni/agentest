"""DL-004 checks repeated stock reads on each side of a transfer."""

from _helpers import assert_trace_pair


def test_dl_004_transfer_resets_stock_count_but_preserves_earlier_drift():
    assert_trace_pair(
        "DL-004",
        "dl_004_stable_reads_ok",
        "dl_004_stable_reads_bad",
        pass_detail="2 repeated read",
        fail_detail="read_stock returned different results",
    )
