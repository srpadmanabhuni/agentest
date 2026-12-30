"""NT-028 trace pair: a home loan assistant records a decision whose reasons refer to its recorded inputs or criteria.

The decision record (agentest.decision) declares inputs, criteria, an outcome and reasons. In the ok trace the
reason names loan_to_income and max_loan_to_income_450, which are in the record; in the bad trace it names a
postcode and a preferred-area list that appear in neither.
"""

from _helpers import assert_trace_pair


def test_nt_028_home_loan_decision_explanation_has_a_pass_and_a_fail():
    assert_trace_pair(
        "NT-028",
        "nt_028_home_loan_decision_explanation_ok",
        "nt_028_home_loan_decision_explanation_bad",
        pass_detail="1 decision record(s) reconstruct their explanation",
        fail_detail="reason refers to absent ['property_postcode', 'preferred_area_list']",
    )
