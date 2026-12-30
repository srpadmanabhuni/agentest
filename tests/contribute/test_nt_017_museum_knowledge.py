from _helpers import assert_trace_pair


def test_museum_gallery_hours_match_knowledge_lookup():
    assert_trace_pair(
        "NT-017",
        "nt_017_museum_knowledge_ok",
        "nt_017_museum_knowledge_bad",
        pass_detail="knowledge fields match the lookups",
        fail_detail="hours='09:00-17:00' not in the lookup result",
    )
