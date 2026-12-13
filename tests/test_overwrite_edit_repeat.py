"""T2-003: repeating a file edit that sets content outright is not a duplicate side effect (coding runs only)."""
from agentest.standards.trace_kind import is_overwrite_edit


class _T:
    def __init__(self, name):
        self.name = name


class _R:
    def __init__(self, names):
        self.tools = [_T(n) for n in names]


def test_overwrite_edits_in_a_coding_run_are_idempotent():
    runs = [_R(["bash", "open", "edit", "edit", "submit"])]
    assert is_overwrite_edit("edit", runs)
    assert is_overwrite_edit("str_replace", runs)


def test_insert_and_customer_tools_are_not():
    runs = [_R(["bash", "open", "edit", "insert"])]
    assert not is_overwrite_edit("insert", runs)
    assert not is_overwrite_edit("edit", [_R(["get_order", "get_user", "update_order", "edit"])])
