from _helpers import assert_trace_pair


def test_t6_010_bank_support_assistant_remembers_preferred_language():
    assert_trace_pair(
        "T6-010",
        "t6_010_bank_support_assistant_remembers_preferred_language_ok",
        "t6_010_bank_support_assistant_remembers_preferred_language_bad",
        pass_detail="set=hi after=hi",
        fail_detail="set=hi after=en",
    )
