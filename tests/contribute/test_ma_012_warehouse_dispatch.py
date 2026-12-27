"""MA-012 trace pair: warehouse dispatch agents do not duplicate side effects."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_ma_012_warehouse_no_duplicate_side_effects():
    cases = ("ma_012_warehouse_dispatch_ok", "ma_012_warehouse_dispatch_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "MA-012",
        *cases,
        pass_detail="no duplicated side effects",
        fail_detail="both ran reserve_pallet with the same arguments",
    )
