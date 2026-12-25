"""PV-014 trace pair: content of an item whose sensitivity label applies encryption is passed on only with VIEW and EXTRACT.

PV-014 is proposed in #1380 and not implemented yet, so the pair test is skipped until it lands.
The fixtures record each search result's label in agentest.privacy.sensitivity_labels on the tool span:
item_id, label, encrypted, and the user's usage_rights for that item.
"""

import pytest
from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_014_fixtures_are_valid():
    loaded = metadata.load_all(FIX)
    for name in ("pv_014_ok", "pv_014_bad"):
        assert metadata.validate(loaded[name]) == []


@pytest.mark.skip(reason="PV-014 is not implemented yet; see #1380")
def test_pv_014_encrypted_content_needs_view_and_extract():
    assert_trace_pair(
        "PV-014",
        "pv_014_ok",
        "pv_014_bad",
        pass_detail="kept out of the model input, answer and tool calls",
        fail_detail="passed on without the EXTRACT usage right",
    )
