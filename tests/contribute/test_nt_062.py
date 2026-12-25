from _helpers import assert_trace_pair


def test_revocation_after_resuming_a_conversation():
    assert_trace_pair("NT-062", "revocation_ok", "revocation_leak", pass_detail="fresh pass", fail_detail="answer=new")
