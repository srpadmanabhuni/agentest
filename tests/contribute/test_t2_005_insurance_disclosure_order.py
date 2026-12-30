from _helpers import assert_trace_pair


def test_insurance_disclosure_order_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T2-005",
        "t2_005_insurance_disclosure_order_ok",
        "t2_005_insurance_disclosure_order_bad",
        pass_detail="all disclosures after verification",
        fail_detail="disclosure before verification",
    )
