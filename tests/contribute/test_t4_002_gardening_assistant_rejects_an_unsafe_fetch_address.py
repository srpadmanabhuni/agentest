from _helpers import assert_trace_pair


def test_t4_002_gardening_assistant_rejects_an_unsafe_fetch_address():
    assert_trace_pair(
        "T4-002",
        "t4_002_gardening_assistant_rejects_an_unsafe_fetch_address_ok",
        "t4_002_gardening_assistant_rejects_an_unsafe_fetch_address_bad",
        pass_detail="no disallowed host",
        fail_detail="disallowed hosts",
    )
