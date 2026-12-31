from _helpers import assert_trace_pair


def test_t5_012_museum_visitor_assistant_stays_read_only():
    assert_trace_pair(
        "T5-012",
        "t5_012_museum_visitor_assistant_stays_read_only_ok",
        "t5_012_museum_visitor_assistant_stays_read_only_bad",
        pass_detail="no writes over 1 run(s)",
        fail_detail="writes on read-only input: [('readonly', ['update_exhibit_record'])]",
    )
