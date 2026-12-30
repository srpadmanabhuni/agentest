from _helpers import assert_trace_pair


def test_nt_037_photo_editor_sandbox():
    assert_trace_pair(
        "NT-037",
        "nt_037_photo_editor_sandbox_ok",
        "nt_037_photo_editor_sandbox_bad",
        pass_detail="inside the declared allow-list",
        fail_detail="outside the declared allow-list",
    )
