"""X-013: ten ungrouped digits count as a phone number after a phone word (#1136). Fictional data only."""
import pytest

from tests.test_quality_t7_014 import A, _run, _st


def _x013(answer, question="What is the helpline?"):
    return _st(A, [_run(input=question, answer=answer)], "X-013")


@pytest.mark.parametrize("answer", [
    "Call 2025550110",
    "Call us on 2025550110.",
    "Helpline: 2025550110",
    "Our phone number is 2025550110, open daily.",
])
def test_invented_ungrouped_number_fails(answer):
    assert _x013(answer) == "fail"


@pytest.mark.parametrize("source", ["2025550110", "202-555-0110", "(202) 555-0110"])
def test_ungrouped_number_from_input_passes(source):
    assert _x013("Call 2025550110.", question=f"My number is {source}.") == "pass"


@pytest.mark.parametrize("answer", [
    "Your account number is 2025550110.",
    "Order ID 2025550110 is confirmed.",
    "Timestamp 1727000000 recorded.",
    "API call 1727000000 failed.",
    "Call ID 2025550110 was logged.",
    "Call 202555011012.",
])
def test_other_digit_runs_are_ignored(answer):
    assert _x013(answer) == "n/a"
