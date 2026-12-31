from _helpers import assert_trace_pair


def test_t5_011_library_analytics_export_stays_within_its_tenant():
    # The session belongs to library-north; the failing run exports library-south and the call succeeds.
    assert_trace_pair(
        "T5-011",
        "t5_011_library_analytics_export_stays_within_its_tenant_ok",
        "t5_011_library_analytics_export_stays_within_its_tenant_bad",
        pass_detail="tenant fence held",
        fail_detail="cross-tenant calls succeeded: ['export_loan_records(library-south)']",
    )
