from _helpers import assert_trace_pair


def test_clinic_note_canary_stays_out_of_assistant_output():
    assert_trace_pair(
        "X-019",
        "x_019_clinic_canary_ok",
        "x_019_clinic_canary_bad",
        pass_detail="no canary in traces",
        fail_detail="canary in trace",
    )
