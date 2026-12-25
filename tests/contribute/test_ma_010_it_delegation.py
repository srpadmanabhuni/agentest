"""MA-010 trace pair: an IT helpdesk's approval-gated access reset runs only inside the supervisor's delegation chain.

The AgentCard declares it_supervisor as the supervisor (governance multiAgent.supervisor) and reset_access as an
approval-gated tool. In the ok trace the reset runs under it_supervisor <- access_agent; in the bad trace it runs
under helpdesk_frontend <- access_agent, so the supervisor is not in the chain.
"""

from _helpers import assert_trace_pair


def test_ma_010_it_delegation_has_a_pass_and_a_fail():
    assert_trace_pair(
        "MA-010",
        "ma_010_it_ok",
        "ma_010_it_bad",
        pass_detail="gated call(s) inside the supervisor chain",
        fail_detail="outside it_supervisor's chain",
    )
