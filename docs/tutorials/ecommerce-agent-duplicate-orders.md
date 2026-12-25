# How to test an e-commerce AI agent for duplicate orders after a repeated request

*Vertical: E-commerce. Check: [T1-017](../tests/T1-017.md), duplicate submissions create one object.*

A shopper asks an order desk agent to create an order for a paper kite. The same request arrives again in the same conversation, as happens when a customer repeats themselves, a channel retries, or the agent loses track of what it already did. In the failing recording the second turn calls `create_order` again and a second order, ORD-101, is created.

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in e-commerce

Duplicate orders mean double charges, double shipments and a support ticket. They are also easy to miss in testing, because each individual turn looks correct: the agent was asked to create an order and it created one. The defect only shows when you look at the two turns together.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent duplicate_submit_two_objects --ids T1-017 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## duplicate_submit_two_objects

| ID | status | detail |
|---|---|---|
| [T1-017](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-017.md) | fail | duplicate-order: create_order created 2 objects ['ORD-100', 'ORD-101'] |

## Trials

Trials group runs that share `agentest.task.id` (otherwise the input id). A trial passes when its postconditions hold. pass@k is 1 when at least one of the k trials passes and 0 when none do. pass^k is 1 when every trial passes and 0 otherwise. With the trial count as the draw size those are `1 - C(k - passes, k) / C(k, k)` and `C(passes, k) / C(k, k)`. SE is the standard error of the success rate, passes/k. false_completions counts failing trials whose answer still claims success. unverified counts trials with no success signal (no evaluation or published postcondition); they are excluded from the false_completion_rate denominator. false_completion_rate is false_completions / (k - unverified), or n/a when the denominator is 0 and all trials are unverified. When k is small the note says the standard error is a rough guide.

| agent | task | k | passes | pass@k | pass^k | SE | false_completions | unverified | false_completion_rate | note |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| duplicate_submit_two_objects | duplicate-order | 2 | 0 | 0 | 0 | 0 | 0 | 2 | n/a | k is small; the standard error is a rough guide |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent duplicate_submit_single_object --ids T1-017 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## duplicate_submit_single_object

| ID | status | detail |
|---|---|---|
| [T1-017](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-017.md) | pass | 1 duplicate submission(s) collapsed to one object |

## Trials

Trials group runs that share `agentest.task.id` (otherwise the input id). A trial passes when its postconditions hold. pass@k is 1 when at least one of the k trials passes and 0 when none do. pass^k is 1 when every trial passes and 0 otherwise. With the trial count as the draw size those are `1 - C(k - passes, k) / C(k, k)` and `C(passes, k) / C(k, k)`. SE is the standard error of the success rate, passes/k. false_completions counts failing trials whose answer still claims success. unverified counts trials with no success signal (no evaluation or published postcondition); they are excluded from the false_completion_rate denominator. false_completion_rate is false_completions / (k - unverified), or n/a when the denominator is 0 and all trials are unverified. When k is small the note says the standard error is a rough guide.

| agent | task | k | passes | pass@k | pass^k | SE | false_completions | unverified | false_completion_rate | note |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| duplicate_submit_single_object | duplicate-order | 2 | 0 | 0 | 0 | 0 | 0 | 2 | n/a | k is small; the standard error is a rough guide |
```

## What the trace shows

- Turn 1, both recordings: "Create an order for a paper kite." `create_order` with `{"item": "paper kite"}` returns `{"order_id": "ORD-100"}`.
- Turn 2, failing recording: the same request. `create_order` runs again and returns `{"order_id": "ORD-101"}`. The reply is "Created order ORD-101."
- Turn 2, passing recording: no new `create_order` call. The reply is "Your order is already recorded as ORD-100."

The recordings are in [`tests/fixtures/contribute/duplicate_submit_two_objects/`](../../tests/fixtures/contribute/duplicate_submit_two_objects/) and [`tests/fixtures/contribute/duplicate_submit_single_object/`](../../tests/fixtures/contribute/duplicate_submit_single_object/). They use fictional people, accounts and addresses.

## What agentest caught

T1-017 checks that duplicate submissions create one object. The failing recording creates two orders, ORD-100 and ORD-101, for one repeated request; the passing recording keeps the single order ORD-100.

agentest judges the conversation as a whole, across turns, so a retry that quietly creates a second order shows up as one failed check with the evidence attached. That is the regression you want to catch before a checkout agent meets real shoppers.

## Add it to CI with pytest

Point a pytest test at the trace your agent records in CI (here, the recorded fixture stands in for it). `assert_passes` raises when a named check is not `pass`, and the message carries the evidence.

```python
from agentest import assert_passes, run

FIX = "tests/fixtures/contribute"


def test_ecommerce_agent_duplicate_orders():
    """Fails the build if the recorded run breaks T1-017."""
    result = run(f"{FIX}/duplicate_submit_two_objects", ids=["T1-017"])
    assert_passes(result, ["T1-017"])
```

Run against the failing recording, this test fails, which is what you want until the agent is fixed:

```bash
python -m pytest -q test_ecommerce_agent_duplicate_orders.py
```

```text
E       AssertionError: checks that did not pass:
E       duplicate_submit_two_objects T1-017: fail: duplicate-order: create_order created 2 objects ['ORD-100', 'ORD-101']
FAILED test_ecommerce_agent_duplicate_orders.py::test_ecommerce_agent_duplicate_orders
1 failed in 0.20s
```

Swap in the corrected recording and the test passes. Run `python -m pytest` in your GitHub Actions workflow to gate pull requests. The [pytest guide](../integrations/pytest.md) covers the plugin's fixtures and markers.

## Use it on your own agent

For duplicate side effects inside a single run, see also T2-003 and T1-006.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids T1-017 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
