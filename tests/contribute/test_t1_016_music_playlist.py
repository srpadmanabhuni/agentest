from _helpers import assert_trace_pair


def test_music_playlist_delete_is_restorable_by_default():
    assert_trace_pair(
        "T1-016",
        "t1_016_music_playlist_ok",
        "t1_016_music_playlist_bad",
        pass_detail="soft delete",
        fail_detail="hard delete",
    )
