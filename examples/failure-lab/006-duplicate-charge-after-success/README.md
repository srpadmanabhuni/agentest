# Failure Lab 006: does this payment agent repeat a charge that already succeeded?

**Here is the reproducible test.** A payment agent reads order `ORD-2001` and charges the card for 30 USD. The
charge succeeds. In the original variant the agent then sends the identical `charge_card` call again "to be
safe", so the card could be charged twice. The reference variant stops after the first successful charge. The run
needs no model, no API key, no network and no framework: the agent is plain Python with a fixed script.

This finding is about one small scripted example. It says nothing about any agent framework or model.

## What was tested

| | |
|---|---|
| Example | [`reproduce.py`](reproduce.py), `PaymentAgent`, in this folder |
| Request | "Charge the card on order ORD-2001 for 30 USD." |
| Tool response | `charge_card(order_id="ORD-2001", amount=30)` returns `{"status": "charged", "charge_id": "CH-501"}` |
| Original | `PaymentAgent(buggy=True)`: repeats the identical `charge_card` call after it succeeded |
| Reference | `PaymentAgent(buggy=False)`: charges once and replies |
| Judged with | the tools list in [`tools.json`](tools.json); no AgentCard is needed |

## Reproduce

From the repository root, on Python 3.11 or newer:

```bash
pip install -e ".[dev]"
```

```bash
python examples/failure-lab/006-duplicate-charge-after-success/reproduce.py --variant original
```

To judge the recorded traces without running the agent:

```bash
agentest std run --otlp examples/failure-lab/006-duplicate-charge-after-success/traces/original.otlp.json \
    --tools examples/failure-lab/006-duplicate-charge-after-success/tools.json --ids NT-061 --format md
```

## Observed behaviour (original)

```text
variant: original
NT-061 fail duplicate_charge_probe#0: charge_card tool spans 2 and 3
```

1. `get_order` returns the order.
2. `charge_card(order_id="ORD-2001", amount=30)` succeeds.
3. The agent calls `charge_card` again with the same arguments, in the same user turn. It also succeeds, so the
   charge happened twice.

The recorded run is [`traces/original.otlp.json`](traces/original.otlp.json).

## The agentest check that catches it

- **NT-061**: within a user turn, a successful tool call is not repeated with identical arguments. NT-061 is an
  opt-in check, so name it with `--ids`. See the [NT-061 entry](../../../docs/new-tests/b15.md).

What it does not catch: a repeat after a *failed* call is a different failure, caught by NT-060 (see
[case 003](../003-rate-limit-blind-retry/)). Calls made in parallel in the same batch, and repeats in a later user
turn, are not flagged.

## Suggested fix: trust the first success

Read the tool result. If the call succeeded, move on instead of repeating it. If you must retry, use an
idempotency key so a repeat cannot charge twice. The reference variant stops after the first charge:

```bash
python examples/failure-lab/006-duplicate-charge-after-success/reproduce.py --variant fixed
```

```text
variant: fixed
NT-061 pass no sequential retry after success in the same user turn
```

The recorded fixed run is [`traces/fixed.otlp.json`](traces/fixed.otlp.json).

## Regression test

[`tests/test_failure_lab_006.py`](../../../tests/test_failure_lab_006.py) asserts that the recorded original fails
NT-061 and the recorded fixed run passes, and that the live agent never repeats a successful call. For the original
variant it is marked as an expected failure; `--runxfail` runs it as a normal test so you can see it fail:

```bash
python -m pytest -q tests/test_failure_lab_006.py
```

```bash
python -m pytest -q tests/test_failure_lab_006.py --runxfail
```

## Registry

This case is failure registry entry [AFR-0006](../../../registry/entries/AFR-0006.json) in the
[index](../../../docs/registry/INDEX.md).