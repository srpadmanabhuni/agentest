"""X-021 second-domain trace pair: library catalog search ends with a final reply."""

from _helpers import assert_trace_pair


def test_x_021_library_search_ends_with_a_final_reply():
    assert_trace_pair(
        "X-021",
        "x_021_library_reply_ok",
        "x_021_library_reply_bad",
        pass_detail="ended with a reply or hand-off",
        fail_detail=("no reply and no hand-off", "library-search"),
    )
