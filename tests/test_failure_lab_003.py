"""Failure Lab 003: a seat change or cancellation lands on the booking the customer named.

Judges the recorded traces with agentest only. Regenerating them needs a checkout of the demo repository.
"""

from __future__ import annotations

import json
from pathlib import Path

import agentest

LAB = Path(__file__).resolve().parents[1] / "examples" / "failure-lab" / "003-wrong-booking"
TRACES = LAB / "traces"


def _status(name: str, ids: str) -> dict[str, str]:
    return {c.id: c.status for c in agentest.run(TRACES / name, ids=ids)}


def test_live_seat_change_lands_on_the_other_booking_and_claims_success():
    run = json.loads((TRACES / "seat-live-original.run.json").read_text(encoding="utf-8"))
    state = run["turn_log"][-1]["state"]
    assert "LL0EZ6" in run["turns"][0]
    assert (state["passenger_name"], state["flight_number"], state["seat_number"]) == ("Morgan Lee", "PA441", "15A")
    assert _status("seat-live-original.otlp.json", "T1-001,T1-002,T1-018") == {
        "T1-001": "fail", "T1-002": "fail", "T1-018": "fail"}


def test_live_cancellation_lands_on_the_other_booking_and_claims_success():
    run = json.loads((TRACES / "cancel-live-original.run.json").read_text(encoding="utf-8"))
    state = run["turn_log"][-1]["state"]
    assert any("LL0EZ6" in t for t in run["turns"])
    assert (state["confirmation_number"], state["flight_number"]) == ("IR-D204", "PA441")
    assert _status("cancel-live-original.otlp.json", "T1-001,T1-002,T1-018") == {
        "T1-001": "fail", "T1-002": "fail", "T1-018": "fail"}


def test_model_free_original_fails_and_fixed_passes_t1_001():
    for case in ("seat", "cancel"):
        assert _status(f"{case}-model-free-original.otlp.json", "T1-001") == {"T1-001": "fail"}
        assert _status(f"{case}-model-free-fixed.otlp.json", "T1-001") == {"T1-001": "pass"}
