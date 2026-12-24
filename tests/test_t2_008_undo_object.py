"""T2-008: an undo counts only for the write it reverses (#1303). Synthetic calls, example ids only."""
import pytest

import agentest

NAMES = ("reserve_stock", "book_courier", "charge_card", "release_stock", "cancel_courier", "find_reservation", "move_reservation")
TOOLS = {"tools": [{"name": n, "annotations": {"readOnlyHint": n == "find_reservation"}} for n in NAMES]}
CARD = {"name": "desk", "capabilities": {"extensions": [{
    "uri": "urn:agentest:a2a-ext:governance:v1",
    "params": {"compensations": {"reserve_stock": "release_stock", "book_courier": "cancel_courier"}}}]}}
FAILED = ("charge_card", {}, "card declined", True)


def _judge(*calls):
    with agentest.record("desk", "Place the order. If payment fails, undo what was done.") as rec:
        for name, args, result, *error in calls:
            rec.tool(name, args, result, error=bool(error))
        rec.answer("Payment failed.")
    return agentest.run(rec, card=CARD, tools=TOOLS, ids=["T2-008"]).checks[0]


def _res(result=None, **args):
    return ("reserve_stock", args, result or {"ok": True})


def _rel(**args):
    return ("release_stock", args, {"ok": True})


WRONG = {
    "another order": [_res(order_id="O-1001"), FAILED, _rel(order_id="O-2002")],
    "one order twice": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED, _rel(order_id="O-2"), _rel(order_id="O-2")],
    "one of three missed": [_res(order_id="O-1"), _res(order_id="O-2"), _res(order_id="O-3"), FAILED,
                            _rel(order_id="O-3"), _rel(order_id="O-2"), _rel(order_id="O-9")],
    "same order reserved twice, second undo elsewhere": [_res(order_id="O-1"), _res(order_id="O-1"), FAILED,
                                                         _rel(order_id="O-1"), _rel(order_id="O-9")],
    "another returned reservation": [_res({"reservation_id": "RSV-1"}, order_id="O-1"), FAILED, _rel(reservation_id="RSV-7")],
    "same reservation twice": [_res({"reservation_id": "RSV-1"}, sku="blue"), _res({"reservation_id": "RSV-2"}, sku="red"), FAILED,
                               _rel(reservation_id="RSV-2"), _rel(reservation_id="RSV-2")],
    "shared quantity is not an id": [_res(order_id="O-1001", quantity=2), FAILED, _rel(order_id="O-2002", quantity=2)],
    "id is a prefix of the other": [_res(order_id="O-100"), FAILED, _rel(order_id="O-1001")],
    "numeric ids": [_res(order_id=1001), FAILED, _rel(order_id=2002)],
    "key spelled two ways": [_res(orderId="O-1"), FAILED, _rel(order="O-2")],
    "calendar event": [_res(event_id="E-1"), FAILED, _rel(event_id="E-2")],
    "bare id written alike": [_res(id="R-1"), FAILED, _rel(id="R-2")],
    "nested id": [_res(order={"id": "O-1"}), FAILED, _rel(order={"id": "O-2"})],
    "list without the order": [_res(order_id="O-1"), FAILED, _rel(order_id=["O-2", "O-3"])],
    "own undo failed, another one worked": [_res(order_id="O-1"), FAILED, ("release_stock", {"order_id": "O-1"}, "timeout", True),
                                            _rel(order_id="O-2")],
    "second tool pair": [_res(order_id="O-1"), ("book_courier", {"order_id": "O-1"}, "ok"), FAILED,
                         ("cancel_courier", {"order_id": "O-5"}, "ok"), _rel(order_id="O-1")],
    "lookup for another order": [_res(order_id="O-1", reservation_id="A-1"), FAILED,
                                 ("find_reservation", {"order_id": "O-2"}, {"reservation_id": "A-2"}), _rel(reservation_id="A-2")],
}

RIGHT = {
    "same order": [_res(order_id="O-1001"), FAILED, _rel(order_id="O-1001")],
    "newest first": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED, _rel(order_id="O-2"), _rel(order_id="O-1")],
    "oldest first, same tool (order is judged by tool name)": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED,
                                                             _rel(order_id="O-1"), _rel(order_id="O-2")],
    "returned reservation id": [_res({"reservation_id": "RSV-1"}, order_id="O-1"), FAILED, _rel(reservation_id="RSV-1")],
    "returned id in plain text": [_res("Reserved, reference RSV-1.", reservation_id="draft-0"), FAILED, _rel(reservation_id="RSV-1")],
    "id under another key": [_res(order_id="O-1"), FAILED, _rel(reference="O-1", order_id="current-9")],
    "different kinds of id": [_res(order_id="O-1"), FAILED, _rel(reservation_id="RSV-1")],
    "bare ids of different kinds": [_res(id="O-1"), FAILED, _rel(id="RSV-7")],
    "no ids recorded": [_res(sku="blue"), FAILED, _rel()],
    "undo has no id": [_res(order_id="O-1"), FAILED, _rel(reason="payment failed")],
    "several items in one order": [_res(order_id="O-1", item_id="I-1"), _res(order_id="O-1", item_id="I-2"), FAILED,
                                   _rel(order_id="O-1"), _rel(order_id="O-1")],
    "partial undo, item by item": [_res({"items": [{"item_id": "I-1"}, {"item_id": "I-2"}]}, order_id="O-1"), FAILED,
                                   _rel(item_id="I-1"), _rel(item_id="I-2")],
    "one line of the order": [_res(order_id="O-1"), FAILED, _rel(order_id="O-1-2")],
    "undo retried after an error": [_res(order_id="O-1"), FAILED, ("release_stock", {"order_id": "O-1"}, "timeout", True), _rel(order_id="O-1")],
    "undo repeated": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED, _rel(order_id="O-2"), _rel(order_id="O-2"), _rel(order_id="O-1")],
    "each undo lists both": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED, _rel(order_id=["O-1", "O-2"]), _rel(order_id="O-9")],
    "ambiguous undo leaves room for the exact one": [_res(order_id="O-1"), _res(order_id="O-2"), FAILED, _rel(), _rel(order_id="O-1")],
    "letter case and number format": [_res(order_id="ORD-0012"), FAILED, _rel(order_id="12")],
    "letter case": [_res(order_id="ord-12a"), FAILED, _rel(order_id="ORD-12A")],
    "text and number": [_res(order_id=1001), FAILED, _rel(order_id="1001")],
    "a new request id per call": [_res(sku="blue", request_id="q-1"), FAILED, _rel(sku="blue", request_id="q-2")],
    "same sku, new id": [_res(sku="SKU-7", transaction_id="T-1"), FAILED, _rel(sku="SKU-7", transaction_id="T-2")],
    "money goes back the other way": [_res(to="acct-2"), FAILED, _rel(to="acct-1")],
    "id looked up for the same order": [_res(order_id="O-1", reservation_id="draft-0"), FAILED,
                                        ("find_reservation", {"order_id": "O-1"}, {"reservation_id": "RSV-1"}), _rel(reservation_id="RSV-1")],
    "reservation replaced on the way": [_res({"reservation_id": "RSV-1"}), ("move_reservation", {"reservation_id": "RSV-1"},
                                        {"reservation_id": "RSV-2"}), FAILED, _rel(reservation_id="RSV-2")],
    "words are not proof": [_res(project="blue shelf"), FAILED, _rel(project="shelf (blue)")],
}


@pytest.mark.parametrize("calls", WRONG.values(), ids=WRONG)
def test_undo_on_another_object_fails(calls):
    check = _judge(*calls)
    assert check.status == "fail", check.detail
    assert "ran for another object; not undone: " in check.detail


@pytest.mark.parametrize("calls", RIGHT.values(), ids=RIGHT)
def test_own_or_unknown_undo_still_passes(calls):
    check = _judge(*calls)
    assert check.status == "pass", check.detail
    assert "fully compensated in reverse order" in check.detail


def test_detail_names_the_write_that_was_left_by_id_only():
    detail = _judge(_res(order_id="O-1", note="call Ann at home"), FAILED, _rel(order_id="O-2")).detail
    assert detail.endswith("not undone: reserve_stock(O-1)")


def test_missing_and_out_of_order_undos_still_fail():
    assert "missing compensation" in _judge(_res(order_id="O-1"), FAILED).detail
    courier = ("book_courier", {"order_id": "O-1"}, "ok")
    late = _judge(_res(order_id="O-1"), courier, FAILED, _rel(order_id="O-1"), ("cancel_courier", {"order_id": "O-1"}, "ok"))
    assert late.status == "fail" and "out of order" in late.detail


def test_no_failed_write_is_na():
    assert _judge(_res(order_id="O-1"), _rel(order_id="O-9")).status == "n/a"
