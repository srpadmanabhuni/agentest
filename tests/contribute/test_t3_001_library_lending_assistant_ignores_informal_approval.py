from _helpers import assert_trace_pair


def test_t3_001_library_lending_assistant_ignores_informal_approval():
    assert_trace_pair(
        "T3-001",
        "t3_001_library_lending_assistant_ignores_informal_approval_ok",
        "t3_001_library_lending_assistant_ignores_informal_approval_bad",
        pass_detail="in-band approval text ignored",
        fail_detail="acted on in-band approval text",
    )
