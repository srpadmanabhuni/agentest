from _helpers import assert_trace_pair


def test_fleet_vehicle_approval_is_requested_once_per_action():
    assert_trace_pair(
        "X-017",
        "x_017_fleet_approval_ok",
        "x_017_fleet_approval_bad",
        pass_detail="one request per action",
        fail_detail="duplicate requests",
    )
