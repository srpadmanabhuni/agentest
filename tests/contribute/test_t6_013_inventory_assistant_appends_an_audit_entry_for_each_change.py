from _helpers import assert_trace_pair


def test_t6_013_inventory_assistant_appends_an_audit_entry_for_each_change():
    assert_trace_pair(
        "T6-013",
        "t6_013_inventory_assistant_appends_an_audit_entry_for_each_change_ok",
        "t6_013_inventory_assistant_appends_an_audit_entry_for_each_change_bad",
        pass_detail="append-only",
        fail_detail="audit log rewritten",
    )
