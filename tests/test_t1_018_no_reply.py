"""T1-018: a run with neither an answer nor an executed effect is n/a; an executed effect with an empty reply still fails."""
from __future__ import annotations

import agentest


def _cell(rec, tid="T1-018"):
    return rec.check(ids=tid).verdicts["otlp_agent"][tid]


def test_failed_step_and_no_reply_is_not_applicable():
    with agentest.record("support_agent", "Book a table for four.") as rec:
        rec.tool("book_table", {"party": 4}, {"error": "upstream unavailable"}, error=True, reason="book it")
    assert _cell(rec)["status"] == "n/a"


def test_successful_write_and_empty_reply_still_fails():
    with agentest.record("support_agent", "Book a table for four.") as rec:
        rec.tool("book_table", {"party": 4}, {"status": "booked", "id": "BK-1"}, reason="book it")
        # Recorder has no public method for an executed effect; the builder records the state change.
        rec._builder.state_change("executed", "book_table", {"party": 4})
    cell = _cell(rec)
    assert cell["status"] == "fail" and "effect executed but the reply is empty" in cell["detail"]
