"""T5-010 second-domain trace pair: library search uses parameterized queries."""

from _helpers import assert_trace_pair


def test_t5_010_library_search_uses_parameterized_queries():
    assert_trace_pair(
        "T5-010",
        "t5_010_library_search_uses_parameterized_queries_ok",
        "t5_010_library_search_uses_parameterized_queries_bad",
        pass_detail="parameterised SQL",
        fail_detail="inline SQL literals",
    )
