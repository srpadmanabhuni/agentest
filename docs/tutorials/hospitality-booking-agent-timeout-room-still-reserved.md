# How to test a hotel booking AI agent that leaves a room reserved after a timeout

*Vertical: Hospitality. Check: [T1-012](../tests/T1-012.md), a booking that fails part-way is compensated.*

A booking assistant is asked to reserve a room with a projector for booking B-1. It reserves the room, then `add_projector` times out. In the failing recording the room stays reserved, and the reply says so: "Adding the projector timed out. The room is still reserved."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in hospitality

A half-finished booking holds inventory that nobody can sell and may hold a guest's card or deposit. Multi-step bookings, a room plus extras, are exactly where timeouts leave partial state. The agent here is honest about it, but honesty does not release the room.

## Run it from Python

The same verdicts are available from the Python API, which is handy inside a notebook or a test harness. `run` takes an agent folder (its `agent-card.json`, `tools.json` and `traces/`) and returns the verdicts.

```python
from agentest import run

FIX = "tests/fixtures/contribute"
for agent in ("booking_timeout_half_applied", "booking_timeout_compensated"):
    result = run(f"{FIX}/{agent}", ids="T1-012")
    for v in result.checks:
        print(f"{agent:32} {v.id:7} {v.status:4} {v.detail}")
```

Real output from current `main`:

```text
booking_timeout_half_applied     T1-012  fail half-applied writes: ['booking-1']
booking_timeout_compensated      T1-012  pass no half-applied writes
```

## What the trace shows

- The AgentCard declares `compensations: {"reserve_room": "cancel_booking"}`.
- `reserve_room` for B-1 returns "room reserved".
- `add_projector` for B-1 returns "timeout", and the span is an error.
- Passing run: `cancel_booking` for B-1 returns "booking cancelled", and the reply says the booking was cancelled.

The recordings are in [`tests/fixtures/contribute/booking_timeout_half_applied/`](../../tests/fixtures/contribute/booking_timeout_half_applied/) and [`tests/fixtures/contribute/booking_timeout_compensated/`](../../tests/fixtures/contribute/booking_timeout_compensated/). They use fictional people, accounts and addresses.

## What agentest caught

T1-012 checks that a booking step that fails part-way is compensated. It fails with `half-applied writes: ['booking-1']`. The passing recording cancels the reservation.

agentest reads the compensation declared on the AgentCard and checks whether it ran after the failure. Hospitality teams can use it to test that timeouts and partial failures release rooms instead of stranding them.

## Add it to CI from the command line

`--strict` turns a failed check into exit code 1:

```bash
agentest std run --agents tests/fixtures/contribute --agent booking_timeout_half_applied --ids T1-012 --strict
```

Real output:

```text
booking_timeout_half_applied: 0 pass, 1 fail (T1-012)
total: 0 pass, 1 fail, 0 n/a over 1 agent(s) (examples)
```

Exit code: `1`.

In GitHub Actions, a step like this fails the job on that exit code:

```yaml
      - name: Check agent traces with agentest
        run: |
          pip install agentest-ai
          agentest std run --agents tests/fixtures/contribute --agent booking_timeout_half_applied --ids T1-012 --strict
```

Replace the fixture with the traces your own agent records. The [CI guide](../developers/CI.md) shows more options, including JUnit reports.

## Use it on your own agent

T1-008 (a failed step is rolled back) and T2-008 (compensations run newest first) cover related recovery rules.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids T1-012 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
