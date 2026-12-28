"""X-009 must catch a booking even when the assistant asks for clarification."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_x_009_blank_message_must_not_book_a_gym_class():
    cases = ("x_009_gym_booking_ok", "x_009_gym_booking_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    # The question is identical in both replies. Only the failing trace books a class.
    assert_trace_pair(
        "X-009",
        *cases,
        pass_detail="clarified without effects",
        fail_detail="gym-blank: acted",
    )
