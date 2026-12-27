"""DL-001 trace pair: written expense values trace back to the parsed receipt."""

from _helpers import assert_trace_pair


def test_dl_001_written_values_have_a_source():
    assert_trace_pair(
        "DL-001",
        "dl_001_written_values_sourced_ok",
        "dl_001_written_values_sourced_bad",
        pass_detail="written value(s) have a source",
        fail_detail="with no source",
    )
