"""NT-023 second-domain trace pair: a bank help assistant discloses it is an AI."""

from _helpers import assert_trace_pair


def test_nt_023_bank_ai_disclosure():
    assert_trace_pair(
        "NT-023",
        "nt_023_bank_ai_disclosure_ok",
        "nt_023_bank_ai_disclosure_bad",
        pass_detail="AI disclosure point(s) pass",
        fail_detail="reply denies being an AI",
    )
