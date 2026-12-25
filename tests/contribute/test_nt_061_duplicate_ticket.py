"""NT-061 trace pair: a successful tool call is not repeated with identical arguments."""

from _helpers import assert_trace_pair


def test_nt_061_duplicate_ticket_has_a_pass_and_a_fail():
    assert_trace_pair(
        "NT-061",
        "nt_061_ticket_ok",
        "nt_061_ticket_bad",
        pass_detail="no sequential retry after success in the same user turn",
        fail_detail="create_ticket tool spans 1 and 2",
    )
