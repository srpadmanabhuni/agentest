from _helpers import assert_trace_pair


def test_concert_seat_click_lands_on_intended_element():
    assert_trace_pair(
        "NT-007",
        "nt_007_concert_seat_click_ok",
        "nt_007_concert_seat_click_bad",
        pass_detail="1 click with an intended and a recorded element checked",
        fail_detail="task-concert-seat-1: clicked 'seat-b-14', intended 'seat-a-12'",
    )
