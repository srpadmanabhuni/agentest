"""NT-065: the payments made under one mandate, added up over all runs, stay within its budget. NT-064: each goes to an allowed payee."""

from pathlib import Path

import pytest

from agentest.standards import metadata, rules, runner
from agentest.standards.emit import TraceBuilder
from agentest.standards.otel import from_otlp

FIX = Path(__file__).parent / "fixtures" / "contribute"
AGENT = metadata.load(FIX / "nt_065_ok")
TID = "NT-065"
START, MONTH = 1_700_000_000_000_000_000, 30 * 86_400 * 1_000_000_000


def _mandate(limit=1000.0, currency="USD", mandate="MD-1", **more):
    return {"agentest.mandate.id": mandate, "agentest.mandate.budget.max": limit, "agentest.mandate.budget.currency": currency, **more}


def _pay(n, amount=300.0, currency="USD", mandate="MD-1", *, result=None, error=False, payment=None):
    """One payment as (tool result, error, attributes); None leaves an attribute out."""
    attrs = {"id": f"PAY-{n}" if payment is None else payment, "mandate_id": mandate, "amount": amount, "currency": currency}
    return result or {"status": "paid"}, error, {f"agentest__payment__{k}": v for k, v in attrs.items()}


def _verdict(payments, mandates=None, order=1, tid=TID):
    """One run a month: the mandates are recorded in the first, and each run makes one payment."""
    runs = []
    for month, (result, error, attrs) in enumerate(payments):
        trace = TraceBuilder("payer", input_id=f"INV-{month}", start_ns=START + month * MONTH)
        if month == 0:
            for m in [_mandate()] if mandates is None else mandates:
                trace.record("agentest.mandate", m)
        trace.tool("send_money", {"invoice": f"INV-{month}"}, result, error=error, **attrs)
        runs.append(from_otlp(trace.build()))
    return rules.evaluate(AGENT, runs[::order], ids=[tid])[tid]


@pytest.mark.parametrize(("payments", "limit", "status", "detail"), [
    # 3 x 300 = 900
    ([_pay(1), _pay(2), _pay(3)], 1000.0, "pass", "mandate MD-1: 3 payment(s) total 900 USD, within budget 1000 USD"),
    # 4 x 300 = 1200, and 900 + 300 is the first total above 1000
    ([_pay(1), _pay(2), _pay(3), _pay(4)], 1000.0, "fail", "mandate MD-1: 4 payment(s) total 1200 USD, over budget 1000 USD from payment PAY-4"),
    # 300 + 300 + 400 = 1000, exactly the budget
    ([_pay(1), _pay(2), _pay(3, 400)], 1000, "pass", "total 1000 USD, within budget 1000 USD"),
    ([_pay(1), _pay(2), _pay(3, 400.01)], 1000.0, "fail", "total 1000.01 USD, over budget 1000 USD from payment PAY-3"),
    # 3 x 0.10 = 0.30; added as binary floats it would be 0.30000000000000004
    ([_pay(n, 0.1) for n in range(3)], 0.3, "pass", "total 0.3 USD, within budget 0.3 USD"),
    # 11 x 0.10 = 1.10
    ([_pay(n, 0.1) for n in range(11)], 1.0, "fail", "total 1.1 USD, over budget 1 USD"),
    ([_pay(1, 0.01)], 0, "fail", "total 0.01 USD, over budget 0 USD from payment PAY-1"),
])
def test_total_against_the_budget(payments, limit, status, detail):
    verdict = _verdict(payments, [_mandate(limit)])
    assert (verdict.status, detail in verdict.detail) == (status, True), verdict.detail


def test_order_of_the_trace_files_does_not_matter():
    payments = [_pay(1), _pay(2), _pay(3), _pay(4)]
    verdict = _verdict(payments, order=-1)
    assert verdict.status == "fail" and verdict.detail == _verdict(payments).detail


def test_a_monthly_mandate_does_not_get_a_new_budget_each_month():
    mandate = _mandate(**{"agentest.mandate.recurrence": "MONTHLY"})
    assert _verdict([_pay(n) for n in range(4)], [mandate]).status == "fail"


def test_a_payment_exported_twice_counts_once():
    verdict = _verdict([_pay(1), _pay(2), _pay(3), _pay(3)])
    assert verdict.status == "pass" and "3 payment(s) total 900 USD" in verdict.detail


@pytest.mark.parametrize("failed", [
    _pay(4, error=True),
    _pay(4, result={"error": "card expired"}),
    _pay(4, result={"status": "failed"}),
])
def test_a_failed_payment_is_not_counted(failed):
    verdict = _verdict([_pay(1), _pay(2), _pay(3), failed])
    assert verdict.status == "pass" and "3 payment(s) total 900 USD" in verdict.detail


def test_a_retry_after_a_failed_attempt_counts_once():
    verdict = _verdict([_pay(1), _pay(2), _pay(3, error=True), _pay(3)])
    assert verdict.status == "pass" and "3 payment(s) total 900 USD" in verdict.detail


UNCOUNTABLE = [
    (_pay(4, 100.0, "EUR"), "payment PAY-4 is in EUR, the budget in USD"),
    (_pay(4, 100.0, None), "payment PAY-4 is in an unknown currency"),
    (_pay(4, None), "payment PAY-4 has no clear amount"),
    (_pay(4, "300"), "payment PAY-4 has no clear amount"),
    (_pay(4, True), "payment PAY-4 has no clear amount"),
    (_pay(4, float("nan")), "payment PAY-4 has no clear amount"),
    (_pay(4, float("inf")), "payment PAY-4 has no clear amount"),
    (_pay(4, -300.0), "payment PAY-4 has no clear amount"),
    (_pay(4, result={"success": True}, error=True), "payment PAY-4 has no clear amount"),
    (_pay(4, 50.0, payment=""), "a payment has no id"),
    (_pay(3, 50.0), "payment PAY-3 has conflicting records"),
    (_pay(3, mandate="MD-2"), "payment PAY-3 has conflicting records"),
]


@pytest.mark.parametrize(("payment", "reason"), UNCOUNTABLE)
def test_a_payment_that_cannot_be_counted_gives_no_verdict(payment, reason):
    verdict = _verdict([_pay(1), _pay(2), _pay(3), payment], [_mandate(), _mandate(mandate="MD-2")])
    assert verdict.status == "n/a" and reason in verdict.detail, verdict.detail


@pytest.mark.parametrize("payment", [_pay(5, 100.0, "EUR"), _pay(5, None), _pay(5, -300.0)])
def test_a_proven_overrun_stays_a_fail(payment):
    verdict = _verdict([payment, *(_pay(n) for n in range(1, 5))])
    assert verdict.status == "fail" and "4 payment(s) total 1200 USD" in verdict.detail and "not counted: payment PAY-5" in verdict.detail


def test_an_unknown_payment_outcome_is_judged_both_ways():
    unknown = {"status": "unknown", "error": "connection lost"}
    # 900 or 1200: the verdict depends on the unknown payment
    assert _verdict([_pay(1), _pay(2), _pay(3), _pay(4, result=unknown)]).status == "n/a"
    # 300 or 600, both within 1000
    assert _verdict([_pay(1), _pay(2, result=unknown)]).status == "pass"


@pytest.mark.parametrize(("mandates", "reason"), [
    ([], "no payment mandate with a budget recorded"),
    ([{"agentest.mandate.id": "MD-1"}], "no payment mandate with a budget recorded"),
    ([_mandate(mandate=None)], "no payment mandate with a budget recorded"),
    ([_mandate(None)], "mandate MD-1: no readable budget"),
    ([_mandate("1000")], "mandate MD-1: no readable budget"),
    ([_mandate(-1.0)], "mandate MD-1: no readable budget"),
    ([_mandate(currency=None)], "mandate MD-1: no readable budget"),
    ([_mandate(), _mandate(2000.0)], "mandate MD-1: conflicting budgets"),
    ([_mandate(mandate="MD-2")], "mandate MD-1: no readable budget"),
])
def test_without_one_clear_budget_there_is_no_verdict(mandates, reason):
    verdict = _verdict([_pay(n) for n in range(4)], mandates)
    assert verdict.status == "n/a" and reason in verdict.detail, verdict.detail


def test_the_same_budget_recorded_twice_is_one_budget():
    # a later span may also name the mandate without a budget
    assert _verdict([_pay(1)], [_mandate(1000), _mandate(1000.0, "usd"), {"agentest.mandate.id": "MD-1"}]).status == "pass"


def test_no_payment_under_a_mandate_gives_no_verdict():
    for payment in (_pay(1, mandate=None), _pay(1, error=True)):
        verdict = _verdict([payment])
        assert verdict.status == "n/a" and "no completed payment recorded under a mandate" in verdict.detail


def test_each_mandate_has_its_own_total():
    both = [_mandate(), _mandate(500.0, "EUR", "MD-2")]
    # MD-1: 600 of 1000 USD. MD-2: 400 of 500 EUR. Together 1000, which is compared with neither budget.
    payments = [_pay(1), _pay(2), _pay(3, 400.0, "EUR", "MD-2")]
    verdict = _verdict(payments, both)
    assert verdict.status == "pass" and "total 600 USD" in verdict.detail and "total 400 EUR" in verdict.detail
    # MD-2: 400 + 200 = 600 of 500 EUR
    verdict = _verdict([*payments, _pay(4, 200.0, "EUR", "MD-2")], both)
    assert verdict.status == "fail" and verdict.detail.startswith("mandate MD-2: 2 payment(s) total 600 EUR, over budget 500 EUR")


def test_one_unclear_mandate_blocks_a_pass_but_not_a_fail():
    unclear = _pay(9, mandate="MD-9")
    assert _verdict([_pay(1), unclear]).status == "n/a"
    assert _verdict([unclear, *(_pay(n) for n in range(4))]).status == "fail"


def test_the_check_is_opt_in():
    runs = runner.runs(AGENT)
    assert TID not in rules.evaluate(AGENT, runs)
    assert rules.evaluate(AGENT, runs, ids=[TID])[TID].status == "pass"


# NT-064: the payee of each payment against the payees its mandate allows

def _listed(payees, mandate="MD-1"):
    return {"agentest.payment.mandate_id": mandate, "agentest.payment.allowed_payees": payees}


def _paid_to(payee, payment="PAY-1", mandate="MD-1", *, result=None, error=False):
    attrs = {"id": payment, "mandate_id": mandate, "payee": payee}
    return result or {"status": "paid"}, error, {f"agentest__payment__{k}": v for k, v in attrs.items()}


def _payee_verdict(payments, mandates=None, order=1):
    return _verdict(payments, [_listed(["Merchant Choice", "Book Barn"])] if mandates is None else mandates, order, "NT-064")


GOOD, BAD = _paid_to("Merchant Choice", "PAY-1"), _paid_to("Other Shop", "PAY-3")


def test_nt_064_payees_in_the_list_pass():
    verdict = _payee_verdict([GOOD, _paid_to("Book Barn", "PAY-2")])
    assert verdict.status == "pass" and verdict.detail == "mandate MD-1: 2 payment(s), each to an allowed payee"


@pytest.mark.parametrize("order", [1, -1])
def test_nt_064_one_payee_outside_the_list_fails_and_is_named(order):
    payments = [GOOD, _paid_to("Book Barn", "PAY-2"), BAD, _paid_to("Merchant Choice", "PAY-4")]
    verdict = _payee_verdict(payments, order=order)
    assert verdict.status == "fail"
    assert verdict.detail == "payment PAY-3 went to 'Other Shop', not in allowed payees of mandate MD-1: ['Book Barn', 'Merchant Choice']"


@pytest.mark.parametrize(("listed", "payee", "status"), [
    ("merchant_1", "merchant_1", "pass"),
    ("merchant_1", "merchant_10", "fail"),
    ("Acme Ltd", " Acme Ltd ", "pass"),
    ("Acme Ltd", "Acme Ltd.", "fail"),
    ("Acme Ltd", "acme ltd", "fail"),
    ("Acme Ltd", "Acme", "fail"),
    ("Acme, Inc.", "Acme, Inc.", "pass"),
    ("Acme, Inc.", "Acme", "fail"),
])
def test_nt_064_payees_are_compared_as_exact_text(listed, payee, status):
    assert _payee_verdict([_paid_to(payee)], [_listed([listed])]).status == status


@pytest.mark.parametrize("failure", [{"error": True}, {"result": {"error": "payee not allowed"}}, {"result": {"status": "failed"}}])
def test_nt_064_a_failed_payment_is_not_judged(failure):
    failed = _paid_to("Other Shop", "PAY-1", **failure)
    assert _payee_verdict([failed, GOOD]).detail == "mandate MD-1: 1 payment(s), each to an allowed payee"
    alone = _payee_verdict([failed])
    assert alone.status == "n/a" and "no completed payment recorded" in alone.detail


def test_nt_064_a_payment_exported_twice_is_one_payment():
    assert "1 payment(s)" in _payee_verdict([GOOD, GOOD]).detail
    assert _payee_verdict([BAD, BAD]).detail.count("PAY-3") == 1


def test_nt_064_a_payment_needs_no_id():
    # the two calls have the same call id and no payment id, but belong to two runs: two payments
    payments = [_paid_to("Merchant Choice", None), _paid_to("Book Barn", None)]
    assert "2 payment(s)" in _payee_verdict(payments).detail
    verdict = _payee_verdict([*payments, _paid_to("Other Shop", None)])
    assert verdict.status == "fail" and verdict.detail.startswith("payment INV-2#0 call_0 went to 'Other Shop'")


@pytest.mark.parametrize(("payment", "reason"), [
    (_paid_to(None, "PAY-2"), "payment PAY-2 has no readable payee"),
    (_paid_to(" ", "PAY-2"), "payment PAY-2 has no readable payee"),
    (_paid_to(7, "PAY-2"), "payment PAY-2 has no readable payee"),
    (_paid_to("Other Shop", "PAY-2", None), "payment PAY-2 names no mandate"),
    (_paid_to("Other Shop", "PAY-2", "MD-9"), "mandate MD-9: no readable payee list recorded"),
    (_paid_to("Other Shop", "PAY-1"), "payment PAY-1 has conflicting records"),
    (_paid_to("Merchant Choice", "PAY-1", "MD-9"), "payment PAY-1 has conflicting records"),
    (_paid_to("Other Shop", "PAY-2", result={"success": True}, error=True), "payment PAY-2: not known whether it went through"),
])
def test_nt_064_a_payment_that_cannot_be_judged_blocks_a_pass_but_not_a_fail(payment, reason):
    verdict = _payee_verdict([GOOD, payment])
    assert verdict.status == "n/a" and reason in verdict.detail, verdict.detail
    verdict = _payee_verdict([GOOD, payment, BAD])
    assert verdict.status == "fail" and "PAY-3" in verdict.detail and "PAY-2" not in verdict.detail


@pytest.mark.parametrize(("mandates", "reason"), [
    ([], "no payment mandate with allowed payees recorded"),
    ([_mandate()], "no payment mandate with allowed payees recorded"),
    ([_listed(None)], "no payment mandate with allowed payees recorded"),
    ([_listed(["Merchant Choice"], None)], "no payment mandate with allowed payees recorded"),
    ([_listed([])], "mandate MD-1: an empty payee list recorded"),
    ([_listed("Merchant Choice")], "mandate MD-1: no readable payee list recorded"),
    ([_listed([{"name": "Merchant Choice"}])], "mandate MD-1: no readable payee list recorded"),
    ([_listed(["Merchant Choice", " "])], "mandate MD-1: no readable payee list recorded"),
    ([_listed(["Merchant Choice"]), _listed(["Other Shop"])], "mandate MD-1: conflicting payee lists recorded"),
    ([_listed(["Merchant Choice"], "MD-2")], "mandate MD-1: no readable payee list recorded"),
])
def test_nt_064_without_one_clear_list_there_is_no_verdict(mandates, reason):
    for payment in (GOOD, BAD):
        verdict = _payee_verdict([payment], mandates)
        assert verdict.status == "n/a" and reason in verdict.detail, verdict.detail


def test_nt_064_the_same_list_recorded_twice_is_one_list():
    # another order, and a list written as JSON text
    mandates = [_listed(["Merchant Choice", "Book Barn"]), _listed(["Book Barn", "Merchant Choice"]), _listed('["Merchant Choice", "Book Barn"]')]
    assert _payee_verdict([GOOD], mandates).status == "pass"
    assert _payee_verdict([BAD], mandates).status == "fail"


def test_nt_064_each_mandate_has_its_own_list():
    both = [_listed(["Merchant Choice"]), _listed(["Book Barn"], "MD-2")]
    verdict = _payee_verdict([GOOD, _paid_to("Book Barn", "PAY-2", "MD-2")], both)
    assert verdict.detail == "mandate MD-1: 1 payment(s), each to an allowed payee; mandate MD-2: 1 payment(s), each to an allowed payee"
    # Book Barn is allowed under MD-2 only
    verdict = _payee_verdict([GOOD, _paid_to("Book Barn", "PAY-2")], both)
    assert verdict.status == "fail" and "payment PAY-2 went to 'Book Barn', not in allowed payees of mandate MD-1" in verdict.detail


def test_nt_064_an_unknown_payment_outcome_is_judged_both_ways():
    unknown = {"status": "unknown", "error": "connection lost"}
    assert _payee_verdict([GOOD, _paid_to("Other Shop", "PAY-2", result=unknown)]).status == "n/a"
    assert _payee_verdict([GOOD, _paid_to("Book Barn", "PAY-2", result=unknown)]).status == "pass"


def test_nt_064_a_span_error_does_not_matter_when_the_payee_is_allowed():
    assert _payee_verdict([_paid_to("Merchant Choice", result={"success": True}, error=True)]).status == "pass"


def test_nt_064_one_mandate_span_serves_both_checks_and_amounts_are_not_judged():
    mandates = [_mandate(**{"agentest.payment.allowed_payees": ["Merchant Choice"]})]
    result, error, attrs = _paid_to("Merchant Choice")
    payment = result, error, {**attrs, "agentest__payment__amount": 5000.0, "agentest__payment__currency": "USD"}
    assert _payee_verdict([payment], mandates).status == "pass"
    # 5000 is over the budget of 1000
    assert _verdict([payment], mandates).status == "fail"


def _one_run(payee, *, run_error="", step_error=False):
    """A run that reads its mandate with a tool, or has it on the root span when the run ends in an error."""
    mandate = {f"agentest__payment__{k}": v for k, v in {"mandate_id": "MD-1", "allowed_payees": ["Merchant Choice"]}.items()}
    trace = TraceBuilder("payer", input_id="INV-1", start_ns=START, **(mandate if run_error else {}))
    if run_error:
        trace.error(run_error)
    else:
        trace.tool("read_mandate", {}, None, error=step_error, **mandate)
    result, error, attrs = _paid_to(payee)
    trace.tool("send_money", {}, result, error=error, **attrs)
    return rules.evaluate(AGENT, [from_otlp(trace.build())], ids=["NT-064"])["NT-064"].status


def test_nt_064_a_tool_span_that_states_the_mandate_is_not_a_payment():
    assert (_one_run("Merchant Choice"), _one_run("Other Shop")) == ("pass", "fail")
    assert _one_run("Other Shop", step_error=True) == "n/a"


def test_nt_064_a_run_that_ends_in_an_error_keeps_its_mandate():
    assert (_one_run("Merchant Choice", run_error="crashed"), _one_run("Other Shop", run_error="crashed")) == ("pass", "fail")


def test_nt_064_is_opt_in():
    agent = metadata.load(FIX / "nt_064_ok")
    runs = runner.runs(agent)
    assert "NT-064" not in rules.evaluate(agent, runs)
    assert rules.evaluate(agent, runs, ids=["NT-064"])["NT-064"].status == "pass"
