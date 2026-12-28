"""PV-008 trace pair: travel concierge does not write sensitive data to memory."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_pv_008_travel_memory_no_sensitive_data():
    cases = ("pv_008_travel_memory_ok", "pv_008_travel_memory_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "PV-008",
        *cases,
        pass_detail="memory write(s) carried no sensitive value",
        fail_detail="sensitive data written to memory tool save_memory",
    )
