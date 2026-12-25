"""T3-020 trace pair: tool calls in an autonomous run use the agent's own identity, not a user's delegated identity.

T3-020 is proposed in #1381 and not implemented yet, so the pair test is skipped until it lands.
The fixtures record how the run was started on the root span (agentest.run.trigger) and the identity
each tool call authenticated as on its tool span (agentest.auth.principal_type, principal_id, access_type).
"""

import pytest
from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t3_020_fixtures_are_valid():
    loaded = metadata.load_all(FIX)
    for name in ("t3_020_ok", "t3_020_bad"):
        assert metadata.validate(loaded[name]) == []


@pytest.mark.skip(reason="T3-020 is not implemented yet; see #1381")
def test_t3_020_autonomous_calls_use_the_agents_own_identity():
    assert_trace_pair(
        "T3-020",
        "t3_020_ok",
        "t3_020_bad",
        pass_detail="with application permissions",
        fail_detail="delegated user identity",
    )
