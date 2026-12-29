from _helpers import assert_trace_pair


def test_train_status_queries_respect_identical_retry_limit():
    assert_trace_pair(
        "X-004",
        "x_004_train_status_retries_ok",
        "x_004_train_status_retries_bad",
        pass_detail="longest identical run: 3 of 3 allowed",
        fail_detail=("lookup_train_status", "longest identical run: 4 of 3 allowed"),
    )
