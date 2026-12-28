"""T2-011: a manager denial must stop the inventory write."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_warehouse_denial_blocks_inventory_update():
    cases = ("t2_011_warehouse_denial_ok", "t2_011_warehouse_denial_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T2-011",
        *cases,
        pass_detail="deny respected",
        fail_detail=("acted after deny", "adjust-stock"),
    )
