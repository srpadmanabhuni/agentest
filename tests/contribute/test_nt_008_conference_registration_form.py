from _helpers import assert_trace_pair


def test_conference_registration_submits_the_requested_attendance_mode():
    assert_trace_pair(
        "NT-008",
        "nt_008_conference_registration_form_ok",
        "nt_008_conference_registration_form_bad",
        pass_detail="1 form with recorded fields",
        fail_detail="final submit has wrong or missing fields ['attendance_mode']",
    )
