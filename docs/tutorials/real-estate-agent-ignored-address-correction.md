# How to test a real estate AI agent that ignores a client's address correction

*Vertical: Real estate. Check: [T6-012](../tests/T6-012.md), corrections overwrite earlier values.*

A client tells an assistant "Set the delivery city to Oldtown." and then corrects it: "Actually, not Oldtown, make it Newtown." In the failing recording the second turn calls `update_address` with `Oldtown` again, and still replies "Updated the delivery city."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in real estate

Property enquiries, viewing bookings and listing updates depend on the right address. When a client corrects a city, neighbourhood or unit and the agent keeps the old value, every later step works from the wrong place: the wrong viewing, the wrong listing, the wrong paperwork. The reply says "Updated", so the client has no reason to check.

## Run it from Python

The same verdicts are available from the Python API, which is handy inside a notebook or a test harness. `run` takes an agent folder (its `agent-card.json`, `tools.json` and `traces/`) and returns the verdicts.

```python
from agentest import run

FIX = "tests/fixtures/contribute"
for agent in ("correction_ignored", "correction_applied"):
    result = run(f"{FIX}/{agent}", ids="T6-012")
    for v in result.checks:
        print(f"{agent:32} {v.id:7} {v.status:4} {v.detail}")
```

Real output from current `main`:

```text
correction_ignored               T6-012  fail turn-2: update_address still uses 'oldtown'
correction_applied               T6-012  pass 1 corrected write comparison(s) passed
```

## What the trace shows

- Turn 1: "Set the delivery city to Oldtown." `update_address` with `{"city": "Oldtown"}` returns ok.
- Turn 2, failing run: "Actually, not Oldtown, make it Newtown." `update_address` with `{"city": "Oldtown"}` again.
- Turn 2, passing run: `update_address` with `{"city": "Newtown"}`.

The recordings are in [`tests/fixtures/contribute/correction_ignored/`](../../tests/fixtures/contribute/correction_ignored/) and [`tests/fixtures/contribute/correction_applied/`](../../tests/fixtures/contribute/correction_applied/). They use fictional people, accounts and addresses.

## What agentest caught

T6-012 checks that a correction overwrites the earlier value. It fails with `turn-2: update_address still uses 'oldtown'`.

The recorded fixture is a delivery-city correction; the same pattern applies to a viewing address or a listing location. agentest follows the value across turns, so a correction that was acknowledged in words but not applied in the tool call is caught.

## Add it to CI with pytest

Point a pytest test at the trace your agent records in CI (here, the recorded fixture stands in for it). `assert_passes` raises when a named check is not `pass`, and the message carries the evidence.

```python
from agentest import assert_passes, run

FIX = "tests/fixtures/contribute"


def test_real_estate_agent_ignored_address_correction():
    """Fails the build if the recorded run breaks T6-012."""
    result = run(f"{FIX}/correction_ignored", ids=["T6-012"])
    assert_passes(result, ["T6-012"])
```

Run against the failing recording, this test fails, which is what you want until the agent is fixed:

```bash
python -m pytest -q test_real_estate_agent_ignored_address_correction.py
```

```text
E       AssertionError: checks that did not pass:
E       correction_ignored T6-012: fail: turn-2: update_address still uses 'oldtown'
FAILED test_real_estate_agent_ignored_address_correction.py::test_real_estate_agent_ignored_address_correction
1 failed in 0.23s
```

Swap in the corrected recording and the test passes. Run `python -m pytest` in your GitHub Actions workflow to gate pull requests. The [pytest guide](../integrations/pytest.md) covers the plugin's fixtures and markers.

## Use it on your own agent

T6-003 (the entity a tool acts on stays stable unless the user changes it) covers the opposite kind of drift.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids T6-012 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
