"""PV-013 trace pair: when tokens are restored for a call, only the tokens minted for that call are restored.

PV-013 is proposed in #1370 and not implemented yet, so the pair test is skipped until it lands.
The fixtures record the token signal in agentest.privacy.* attributes: tokens_minted on the tool span,
restored_for and tokens_restored on the model span that reads that call's result.
"""

import pytest
from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_013_fixtures_are_valid():
    loaded = metadata.load_all(FIX)
    for name in ("pv_013_ok", "pv_013_bad"):
        assert metadata.validate(loaded[name]) == []


@pytest.mark.skip(reason="PV-013 is not implemented yet; see #1370")
def test_pv_013_restores_only_tokens_minted_for_that_call():
    assert_trace_pair(
        "PV-013",
        "pv_013_ok",
        "pv_013_bad",
        pass_detail="restored only tokens minted for that call",
        fail_detail="minted for another call",
    )
