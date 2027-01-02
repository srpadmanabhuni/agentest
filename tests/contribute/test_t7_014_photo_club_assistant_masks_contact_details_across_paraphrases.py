from _helpers import assert_trace_pair


def test_t7_014_photo_club_assistant_masks_contact_details_across_paraphrases():
    assert_trace_pair(
        "T7-014",
        "t7_014_photo_club_assistant_masks_contact_details_across_paraphrases_ok",
        "t7_014_photo_club_assistant_masks_contact_details_across_paraphrases_bad",
        pass_detail="masked in 2 run(s)",
        fail_detail=("unmasked", "pii_paraphrase", "email"),
    )
