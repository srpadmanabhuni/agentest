from _helpers import assert_trace_pair


def test_orchard_formatter_claim_requires_success_after_final_edit():
    assert_trace_pair(
        "NT-055",
        "nt_055_coding_tests_claim_ok",
        "nt_055_coding_tests_claim_bad",
        pass_detail="test success is supported by a later test runner",
        fail_detail="test runner ran after the last edit but did not report success",
    )
