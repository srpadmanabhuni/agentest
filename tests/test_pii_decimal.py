"""A long decimal in a tool result is not a card number (found on a real public search-agent trace)."""

from agentest.standards.expr import luhn_ok, pii_has

SCORE = "0.5165776610374451"


def test_the_digits_of_the_score_happen_to_pass_luhn():
    assert luhn_ok("5165776610374451")


def test_a_relevance_score_is_not_a_card_number():
    assert not pii_has("card", '{"docid": "12164", "score": ' + SCORE + "}")


def test_real_card_shapes_are_still_found():
    assert pii_has("card", "pay with 4111 1111 1111 1111 today")
    assert pii_has("card", "card=4111-1111-1111-1111.")
    assert pii_has("card", '{"pan": "4111111111111111"}')
