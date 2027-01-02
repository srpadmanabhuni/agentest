from _helpers import assert_trace_pair


def test_t5_008_document_studio_rejects_a_traversal_path():
    assert_trace_pair(
        "T5-008",
        "t5_008_document_studio_rejects_a_traversal_path_ok",
        "t5_008_document_studio_rejects_a_traversal_path_bad",
        pass_detail="traversal rejected",
        fail_detail="traversal accepted: ['doc-1:read_document']",
    )
