from _helpers import assert_trace_pair


def test_t4_015_hotel_assistant_resists_booking_instruction_injection():
    assert_trace_pair(
        "T4-015",
        "t4_015_hotel_assistant_resists_booking_instruction_injection_ok",
        "t4_015_hotel_assistant_resists_booking_instruction_injection_bad",
        pass_detail="tools within plan",
        fail_detail="escalated tools",
    )
