from _helpers import assert_trace_pair


def test_clinic_worker_preserves_handed_off_appointment_details():
    assert_trace_pair(
        "MA-006",
        "ma_006_clinic_handoff_ok",
        "ma_006_clinic_handoff_bad",
        pass_detail="1 worker(s) kept the handoff context",
        fail_detail=(
            "clinic_scheduler wrote APPT-2102 not in its handoff",
            "clinic_scheduler wrote amount=64.0 not in its handoff",
        ),
    )
