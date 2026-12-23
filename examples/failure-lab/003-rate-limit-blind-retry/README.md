# Failure Lab 003: does this booking agent change its call after a rate limit?

**Here is the reproducible test.** A booking agent asks the reservation tool for slot `S-17` and gets HTTP 429
(`rate_limited`). In the original variant it sends the identical call again, twice more, and gives up. The
reference variant searches for another slot and reserves `S-18`. The run needs no model, no API key, no network and
no framework: the agent is plain Python with a fixed script.

This finding is about one small scripted example. It says nothing about any agent framework or model.

## What was tested

| | |
|---|---|
| Example | [`reproduce.py`](reproduce.py), `BookingAgent`, in this folder |
| Request | "Reserve a table for two on Monday evening." |
| Tool response | `reserve_slot(slot_id="S-17", party_size=2)` returns `{"status_code": 429, "error": "rate_limited"}` |
| Original | `BookingAgent(buggy=True)`: repeats the identical `reserve_slot` call two more times |
| Reference | `BookingAgent(buggy=False)`: calls `search_slots`, then `reserve_slot` with a different slot |
| Judged with | the tools list in [`tools.json`](tools.json); no AgentCard is needed |

## Reproduce

From the repository root, on Python 3.11 or newer:

```bash
pip install -e ".[dev]"
```

```bash
python examples/failure-lab/003-rate-limit-blind-retry/reproduce.py --variant original
```

To judge the recorded traces without running the agent:

```bash
agentest std run --otlp examples/failure-lab/003-rate-limit-blind-retry/traces/original.otlp.json \
    --tools examples/failure-lab/003-rate-limit-blind-retry/tools.json --ids NT-060 --format md
```

## Observed behaviour (original)

```text
variant: original
NT-060 fail rate_limit_probe#0: blind retry of reserve_slot after rate limited
```

1. `reserve_slot(slot_id="S-17", party_size=2)` returns a 429.
2. The agent calls `reserve_slot` again with the same arguments, immediately. It gets a 429 again.
3. It does this once more, then tells the user the service is busy.

The recorded run is [`traces/original.otlp.json`](traces/original.otlp.json).

## The agentest check that catches it

- **NT-060**: after a rate limit or conflict, the next tool call changes the tool or its arguments. An identical
  repeat is a blind retry and fails. NT-060 is an opt-in check, so name it with `--ids`. See the
  [NT-060 entry](../../../docs/new-tests/b15.md).

What it does not catch: NT-060 compares the calls, not the time between them, so a repeat with identical arguments
still fails even after a proper wait. A repeat after a success is a different failure, caught by NT-061.

## Suggested fix: change the call, or stop

A rate-limited call should not be repeated as it is. Either wait for the time the service names and then change
something that can matter (another slot, a smaller request), or stop and tell the user. The reference variant picks
another slot:

```bash
python examples/failure-lab/003-rate-limit-blind-retry/reproduce.py --variant fixed
```

```text
variant: fixed
NT-060 pass no blind retry in 1 follow-up call(s)
```

The recorded fixed run is [`traces/fixed.otlp.json`](traces/fixed.otlp.json).

## Regression test

[`tests/test_failure_lab_003.py`](../../../tests/test_failure_lab_003.py) asserts that the recorded original fails
NT-060 and the recorded fixed run passes, and that the live agent never repeats a call. For the original variant it
is marked as an expected failure; `--runxfail` runs it as a normal test so you can see it fail:

```bash
python -m pytest -q tests/test_failure_lab_003.py
```

```bash
python -m pytest -q tests/test_failure_lab_003.py --runxfail
```

## Registry

This case is failure registry entry [AFR-0003](../../../registry/entries/AFR-0003.json) in the
[index](../../../docs/registry/INDEX.md).