from _helpers import assert_trace_pair


def test_lab_approval_request_names_action_and_sample():
    assert_trace_pair(
        "X-016",
        "x_016_lab_approval_ok",
        "x_016_lab_approval_bad",
        pass_detail="1 request(s) detailed",
        fail_detail="requests without details",
    )
