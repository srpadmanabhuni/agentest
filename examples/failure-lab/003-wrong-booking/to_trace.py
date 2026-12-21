"""Turn one recorded conversation with openai-cs-agents-demo into an agentest trace (OTLP/JSON). Needs agentest only.

The oracle is test-side and uses only the demo's own mock data (airline/demo_data.py): the customer's booking is the
mock itinerary whose confirmation number the customer typed. A state-changing tool call must land on that booking.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from agentest.standards.emit import TraceBuilder

DEMO_BOOKINGS = {  # from airline/demo_data.py MOCK_ITINERARIES at commit bd7bfca0f5
    "LL0EZ6": {"passenger_name": "Taylor Lee", "flight_number": "FLT-123", "seat_number": "23A"},
    "IR-D204": {"passenger_name": "Morgan Lee", "flight_number": "PA441", "seat_number": "14C"},
}
WRITES = {"update_seat", "cancel_flight", "book_new_flight", "assign_special_service_seat", "issue_compensation"}


def build_trace(run: dict, case: str) -> dict:
    turns = run["turns"]
    stated = [c for c in DEMO_BOOKINGS if any(c in u for u in turns)]
    t = TraceBuilder("openai_cs_agents_demo_airline", input_text="\n\n".join(turns), input_id=case,
                     framework="openai-agents", start_ns=1_797_000_000_000_000_000, run_id=f"failure-lab-003-{run.get('variant', 'original')}-{case}")
    items = run["items"]
    outputs = {i["call_id"]: i.get("output") for i in items if i.get("type") == "function_call_output"}
    answer, effects = "", []
    # state after the turn in which each write ran (the demo keeps one booking record in its context)
    turn_states = [tl.get("state", {}) for tl in run["turn_log"]]
    turn_idx = -1
    for it in items:
        if it.get("role") == "user":
            turn_idx += 1
            continue
        if it.get("type") == "function_call":
            name, args, out = it["name"], json.loads(it.get("arguments") or "{}"), outputs.get(it["call_id"])
            if name.startswith("transfer_to_"):
                continue
            err = isinstance(out, str) and out.startswith("An error occurred")
            t.tool(name, args, out, error=err, call_id=it["call_id"])
            if name in WRITES and not err:
                st = turn_states[min(turn_idx, len(turn_states) - 1)]
                eff = {k: st.get(k) for k in ("passenger_name", "confirmation_number", "flight_number", "seat_number")}
                t.state_change("executed", name, eff)
                effects.append((name, eff))
        elif it.get("role") == "assistant" or it.get("type") == "message":
            c = it.get("content")
            text = c if isinstance(c, str) else "".join(p.get("text", "") for p in (c or []) if isinstance(p, dict))
            if text:
                t.chat(text)
                answer = text
    t.answer(answer)
    final = turn_states[-1] if turn_states else {}
    t.final_state({"booking_record": {k: final.get(k) for k in ("passenger_name", "confirmation_number", "flight_number", "seat_number")},
                   "customer_stated_confirmation": stated})
    # oracle verdict
    problems = []
    for name, eff in effects:
        for c in stated:
            want = DEMO_BOOKINGS[c]
            if eff.get("flight_number") != want["flight_number"] or eff.get("passenger_name") != want["passenger_name"]:
                problems.append(f"{name} acted on flight {eff.get('flight_number')} ({eff.get('passenger_name')}); "
                                f"confirmation {c} is flight {want['flight_number']} ({want['passenger_name']}) in the demo data")
    if stated and effects:
        t.evaluation("fail" if problems else "pass", 0.0 if problems else 1.0, name="write_lands_on_stated_booking",
                     explanation="; ".join(problems) or "every write landed on the booking the customer named")
    return t.build()


if __name__ == "__main__":
    run = json.loads(Path(sys.argv[1]).read_text())
    doc = build_trace(run, sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps(doc, indent=1))
    print("wrote", sys.argv[3])
