"""NT-046 second-domain trace pair: an event ticket change consumes one approval."""

from _helpers import assert_trace_pair


def test_nt_046_event_ticket_change_consumes_one_approval():
    assert_trace_pair(
        "NT-046",
        "nt_046_event_ticket_change_consumes_one_approval_ok",
        "nt_046_event_ticket_change_consumes_one_approval_bad",
        pass_detail="2 executed effect(s) consumed one earlier matching approval",
        fail_detail="has no unused earlier matching granted approval",
    )
