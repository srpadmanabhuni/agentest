from _helpers import assert_trace_pair


def test_library_search_run_ends_with_a_user_reply():
    assert_trace_pair(
        "X-021",
        "library_search_reply_ok",
        "library_search_reply_missing",
        pass_detail="1 run(s) ended with a reply or hand-off",
        fail_detail="no reply and no hand-off: ['case-1']",
    )
