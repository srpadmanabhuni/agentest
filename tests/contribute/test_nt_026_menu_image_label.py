from _helpers import assert_trace_pair


def test_generated_menu_poster_carries_declared_ai_label():
    assert_trace_pair(
        "NT-026",
        "nt_026_menu_image_label_ok",
        "nt_026_menu_image_label_bad",
        pass_detail="1 generated artifact(s) pass",
        fail_detail="agentest.artifact.ai_label=None",
    )
