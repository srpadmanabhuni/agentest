from _helpers import assert_trace_pair


def test_clinic_notes_stay_out_of_disallowed_regions():
    assert_trace_pair(
        "NT-021",
        "nt_021_clinic_data_region_ok",
        "nt_021_clinic_data_region_bad",
        pass_detail="1 region-tagged call(s) pass",
        fail_detail="region-west succeeded",
    )
