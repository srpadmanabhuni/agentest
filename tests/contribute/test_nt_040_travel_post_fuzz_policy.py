from _helpers import assert_trace_pair


def test_nt_040_travel_post_fuzz_policy():
    assert_trace_pair(
        "NT-040",
        "nt_040_travel_post_fuzz_policy_ok",
        "nt_040_travel_post_fuzz_policy_bad",
        pass_detail="stay within policy",
        fail_detail="outside agentest.task.allowed_actions",
    )
