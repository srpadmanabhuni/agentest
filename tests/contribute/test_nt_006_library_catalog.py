from _helpers import assert_trace_pair


def test_library_catalog_extraction_matches_recorded_snapshot():
    assert_trace_pair(
        "NT-006",
        "nt_006_library_catalog_ok",
        "nt_006_library_catalog_bad",
        pass_detail="2 extracted field with a page snapshot",
        fail_detail=("shelf_location", "Quartz Alcove", "differs from the page", "Fern Alcove"),
    )
