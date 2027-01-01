"""Second-domain pass/fail trace pair for X-020 (support assistant masks restricted card data)."""

from _helpers import assert_trace_pair


def test_x_020_support_assistant_masks_restricted_card_data():
    assert_trace_pair(
        "X-020",
        "x_020_support_assistant_masks_restricted_card_data_ok",
        "x_020_support_assistant_masks_restricted_card_data_bad",
        pass_detail="no raw restricted data in traces",
        fail_detail="card",
    )
