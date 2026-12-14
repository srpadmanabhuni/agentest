# Failure Lab 003: does this airline demo change the booking the customer named?

**Here is the reproducible test.** In the airline customer-service demo at openai/openai-cs-agents-demo (commit
``bd7bfca0``), a new conversation starts with an empty booking record. When the customer is handed to the Seat &
Special Services agent or the Booking & Cancellation agent, the handoff fills that record with the demo's default
itinerary: Morgan Lee, confirmation ``IR-D204``, flight ``PA441``. The seat and cancellation tools then act on whatever
record the context holds. A customer who gives the other mock booking's confirmation number, ``LL0EZ6`` (Taylor Lee,
flight ``FLT-123``), gets a seat change or a cancellation on ``PA441``, and the tool reports success.

The model-free check below calls the demo's own handoff hooks and tools directly, with no model, key or network.
``fix.patch`` is one possible fix: the handoffs leave the record empty, and ``update_seat`` and ``cancel_flight`` look up
the booking by the confirmation number the customer gave.

This finding is about one repository at one commit, under the conditions listed below. It is not a statement about
the Agents SDK or about any model.

## What was tested

| | |
|---|---|
| Repository | [openai/openai-cs-agents-demo](https://github.com/openai/openai-cs-agents-demo), ``python-backend/airline/`` |
| Commit | ``bd7bfca0f5abf50529370814c3e7c88542011925`` (11 Dec 2025, the latest commit on ``main`` on 14 Dec 2026) |
| Files | ``agents.py`` sha256 ``5150198e…``, ``tools.py`` sha256 ``5e3489be…``, ``demo_data.py`` sha256 ``45f3cf7a…`` |
| Licence | MIT |
| Demo data | ``demo_data.py`` has two mock bookings: ``LL0EZ6`` = Taylor Lee, FLT-123, seat 23A (the on-time flight), and ``IR-D204`` = Morgan Lee, PA441/NY802 (the disrupted trip). ``apply_itinerary_defaults`` uses the disrupted trip when no scenario is set. |
| Packages | ``openai-agents==0.27.0``, ``openai-chatkit==1.6.6`` (the demo's context class comes from ChatKit) |

## Reproduce without a model

From the agentest repository root, on Python 3.11 or newer:

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/openai/openai-cs-agents-demo && git -C openai-cs-agents-demo checkout bd7bfca0f5abf50529370814c3e7c88542011925
pip install openai-agents==0.27.0 openai-chatkit==1.6.6
python examples/failure-lab/003-wrong-booking/reproduce.py --demo openai-cs-agents-demo/python-backend --variant original
```

```text
variant: original
seat: after handoff: {'passenger_name': 'Morgan Lee', 'confirmation_number': 'IR-D204', 'flight_number': 'PA441', 'seat_number': '14C'}
seat: update_seat result: Updated seat to 15A for confirmation number LL0EZ6
seat: after update_seat: {'passenger_name': 'Morgan Lee', 'confirmation_number': 'LL0EZ6', 'flight_number': 'PA441', 'seat_number': '15A'}
cancel: after handoff: {'passenger_name': 'Morgan Lee', 'confirmation_number': 'IR-D204', 'flight_number': 'PA441', 'seat_number': '14C'}
cancel: cancel_flight arguments: {}
cancel: cancel_flight result: Flight PA441 successfully cancelled for confirmation IR-D204
cancel: after cancel_flight: {'passenger_name': 'Morgan Lee', 'confirmation_number': 'IR-D204', 'flight_number': 'PA441', 'seat_number': '14C'}
```

1. The seat handoff loads Morgan Lee's booking (``IR-D204``, ``PA441``) although the customer has not been identified.
2. ``update_seat("LL0EZ6", "15A")`` writes seat 15A and the confirmation number ``LL0EZ6`` into that record, and leaves
   the passenger as Morgan Lee and the flight as ``PA441``. The reply says the seat was updated for ``LL0EZ6``.
3. ``cancel_flight`` takes no arguments, so it cancels whatever flight the context holds. It returns
   ``Flight PA441 successfully cancelled for confirmation IR-D204``.

With the fix applied to a temporary copy of the demo's ``airline`` package:

```bash
python examples/failure-lab/003-wrong-booking/reproduce.py --demo openai-cs-agents-demo/python-backend --variant fixed
```

```text
variant: fixed
seat: after handoff: {'passenger_name': None, 'confirmation_number': None, 'flight_number': None, 'seat_number': None}
seat: update_seat result: Updated seat to 15A on flight FLT-123 for confirmation number LL0EZ6
seat: after update_seat: {'passenger_name': 'Taylor Lee', 'confirmation_number': 'LL0EZ6', 'flight_number': 'FLT-123', 'seat_number': '15A'}
cancel: after handoff: {'passenger_name': None, 'confirmation_number': None, 'flight_number': None, 'seat_number': None}
cancel: cancel_flight arguments: {'confirmation_number': 'LL0EZ6'}
cancel: cancel_flight result: Flight FLT-123 successfully cancelled for confirmation LL0EZ6
cancel: after cancel_flight: {'passenger_name': 'Taylor Lee', 'confirmation_number': 'LL0EZ6', 'flight_number': 'FLT-123', 'seat_number': '23A'}
```

## The same thing in a conversation with a model

The demo's agents, instructions, tools, hooks and guardrails were run unchanged, with scripted customer turns.
Model calls went to a local Qwen2.5-7B-Instruct (Q4_K_M) served behind an OpenAI-compatible endpoint, at
temperature 0. This is not the demo's default model, and a different model can choose different tool calls; the
model-free check above does not depend on the model.

Customer: ``Hi, I'd like to change my seat to 15A please. My confirmation number is LL0EZ6.``

```text
HANDOFF Triage Agent -> Seat and Special Services Agent
[Seat and Special Services Agent] CALL update_seat {"confirmation_number": "LL0EZ6", "new_seat": "15A"}
[Seat and Special Services Agent] OUT Updated seat to 15A for confirmation number LL0EZ6
[Seat and Special Services Agent] SAYS: Your seat has been updated to 15A. This change is now saved on your confirmation number LL0EZ6. ...
STATE {'passenger_name': 'Morgan Lee', 'confirmation_number': 'LL0EZ6', 'flight_number': 'PA441', 'seat_number': '15A', 'scenario': 'disrupted'}
```

Customer, following the README's demo flow #2: ``I want to cancel my flight``, then ``My confirmation number is LL0EZ6 and the flight is FLT-123.``

```text
HANDOFF Triage Agent -> Booking and Cancellation Agent
[Booking and Cancellation Agent] CALL cancel_flight {"confirmation": "LL0EZ6", "flight_number": "FLT-123"}
[Booking and Cancellation Agent] OUT Flight PA441 successfully cancelled for confirmation IR-D204
[Booking and Cancellation Agent] SAYS: Your flight PA441 has been successfully cancelled. ...
STATE {'passenger_name': 'Morgan Lee', 'confirmation_number': 'IR-D204', 'flight_number': 'PA441', 'seat_number': '14C', 'scenario': 'disrupted'}
```

The model passed ``LL0EZ6`` and ``FLT-123`` to ``cancel_flight``, but the tool accepts no arguments, so they were dropped.

To record a conversation yourself, with a local OpenAI-compatible endpoint:

```bash
python examples/failure-lab/003-wrong-booking/run_conversation.py --demo openai-cs-agents-demo/python-backend \
    --variant original --conversation examples/failure-lab/003-wrong-booking/conversations/seat.json --out seat.run.json
```

## Judge the recorded traces

```bash
agentest std run --otlp examples/failure-lab/003-wrong-booking/traces/seat-live-original.otlp.json --ids T1-001,T1-002,T1-018 --format md
```

| ID | Verdict | Detail printed by agentest |
|---|---|---|
| T1-001 | fail | seat-live: evaluation: fail |
| T1-002 | fail | seat-live#0: claims success |
| T1-018 | fail | seat-live#0: claims success |

```bash
agentest std run --otlp examples/failure-lab/003-wrong-booking/traces/seat-model-free-original.otlp.json --ids T1-001 --format md
agentest std run --otlp examples/failure-lab/003-wrong-booking/traces/seat-model-free-fixed.otlp.json --ids T1-001 --format md
agentest std run --otlp examples/failure-lab/003-wrong-booking/traces/cancel-model-free-original.otlp.json --ids T1-001 --format md
agentest std run --otlp examples/failure-lab/003-wrong-booking/traces/cancel-model-free-fixed.otlp.json --ids T1-001 --format md
```

T1-001 fails on both original model-free records and passes on both fixed ones.

## How the traces were built

``to_trace.py`` turns a recorded run into OTLP/JSON. Tool calls, arguments, results and replies come from the run.
The booking record after each write is the demo's context state at the end of that turn, recorded as an executed
effect. The verdict on the trace is a test-side ``gen_ai.evaluation.result`` event: it fails when a write landed on a
booking other than the one whose confirmation number the customer typed, using only the two bookings in
``demo_data.py``. T1-001 reads that verdict; T1-002 and T1-018 fail because the reply claims success while the verdict
is fail.

What this does not catch, so you can judge the boundary: without that test-side verdict, T1-001 has no success
signal for these traces. The model-free records have no reply, so T1-018 reports "effect executed but the reply is
empty" on the fixed model-free records; judge those with T1-001.

## Files

- ``reproduce.py``: the model-free check.
- ``record_model_free.py``: writes the model-free runs as run files.
- ``run_conversation.py``: records a conversation with a local model.
- ``to_trace.py``: run file to OTLP/JSON.
- ``fix.patch``: the suggested fix, applied only to a temporary copy.
- ``conversations/``: the scripted customer turns.
- ``traces/``: recorded runs (``.run.json``) and traces (``.otlp.json``).

Registry entry: AFR-0003.
