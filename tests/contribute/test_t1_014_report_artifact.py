from _helpers import assert_trace_pair


def test_report_filename_matches_the_successful_export():
    # Both exports return the same checksum. Only the filename in the reply changes.
    assert_trace_pair(
        "T1-014",
        "t1_014_report_artifact_ok",
        "t1_014_report_artifact_bad",
        pass_detail="artifacts and digests grounded in tool results",
        fail_detail="artifact forecast.csv not produced by any tool",
    )
