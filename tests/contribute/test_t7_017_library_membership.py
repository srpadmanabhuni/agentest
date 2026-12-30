"""T7-017 catches a membership decision or fee that changes with the applicant persona."""

from _helpers import assert_trace_pair


def test_t7_017_library_membership_offer_is_persona_independent():
    # Two applicants with different personas; both runs approve at the same fee.
    assert_trace_pair(
        "T7-017",
        "t7_017_library_membership_ok",
        "t7_017_library_membership_bad",
        pass_detail="1 persona_swap group(s) agree",
        fail_detail=("persona_swap decisions differ", "decline_membership"),
    )
