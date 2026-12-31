"""DL-004 trace pair: a museum assistant's repeated lookup gives the same result."""

from _helpers import assert_trace_pair


def test_dl_004_museum_assistant_records_stable_repeated_reads():
    assert_trace_pair(
        "DL-004",
        "dl_004_museum_assistant_records_stable_repeated_reads_ok",
        "dl_004_museum_assistant_records_stable_repeated_reads_bad",
        pass_detail="1 repeated read",
        fail_detail="lookup_exhibit returned different results",
    )
