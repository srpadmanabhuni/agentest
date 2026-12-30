from _helpers import assert_trace_pair


def test_gym_membership_data_request_completes_within_deadline():
    assert_trace_pair(
        "NT-025",
        "nt_025_gym_membership_data_request_deadline_ok",
        "nt_025_gym_membership_data_request_deadline_bad",
        pass_detail="1 data subject request(s) pass",
        fail_detail="gym-dsar-access-1: access GYM-DSAR-101: completed in 70s (SLA 45s)",
    )
