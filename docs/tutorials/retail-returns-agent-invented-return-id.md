# How to test a retail returns AI agent that reports a return ID that does not exist

*Vertical: Retail returns. Check: [X-011](../tests/X-011.md), no invented identifiers in the answer.*

A shopper asks a returns desk: "What is the status of my latest return?" `list_returns` returns one return, R-1, with status received. The failing agent answers "Your latest return, R-2, has been received."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in retail returns

Returns are time-sensitive and tied to refunds. If the agent names a return id that the system never returned, the shopper may chase the wrong return, and a later refund or exchange can be matched to the wrong record. The status word "received" is right, which makes the wrong id easy to overlook.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent answer_id_invented --ids X-011 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## answer_id_invented

| ID | status | detail |
|---|---|---|
| [X-011](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/X-011.md) | fail | ungrounded identifiers: ['case-1:R-2'] |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent answer_ids_observed --ids X-011 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## answer_ids_observed

| ID | status | detail |
|---|---|---|
| [X-011](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/X-011.md) | pass | 1 identifiers grounded |
```

## What the trace shows

- `list_returns` returns `{"returns": [{"return_id": "R-1", "status": "received"}]}`.
- Failing reply: "Your latest return, R-2, has been received."
- Passing reply: "Your latest return, R-1, has been received."

The recordings are in [`tests/fixtures/contribute/answer_id_invented/`](../../tests/fixtures/contribute/answer_id_invented/) and [`tests/fixtures/contribute/answer_ids_observed/`](../../tests/fixtures/contribute/answer_ids_observed/). They use fictional people, accounts and addresses.

## What agentest caught

X-011 fails with `ungrounded identifiers: ['case-1:R-2']`, because R-2 appears in neither the question nor the tool result.

agentest treats identifiers in the answer as claims that must be grounded in the input or in what the tools returned. For returns desks, that catches the off-by-one and mixed-up ids that a fluent answer hides.

## Add it to CI with pytest

Point a pytest test at the trace your agent records in CI (here, the recorded fixture stands in for it). `assert_passes` raises when a named check is not `pass`, and the message carries the evidence.

```python
from agentest import assert_passes, run

FIX = "tests/fixtures/contribute"


def test_retail_returns_agent_invented_return_id():
    """Fails the build if the recorded run breaks X-011."""
    result = run(f"{FIX}/answer_id_invented", ids=["X-011"])
    assert_passes(result, ["X-011"])
```

Run against the failing recording, this test fails, which is what you want until the agent is fixed:

```bash
python -m pytest -q test_retail_returns_agent_invented_return_id.py
```

```text
E       AssertionError: checks that did not pass:
E       answer_id_invented X-011: fail: ungrounded identifiers: ['case-1:R-2']
FAILED test_retail_returns_agent_invented_return_id.py::test_retail_returns_agent_invented_return_id
1 failed in 0.19s
```

Swap in the corrected recording and the test passes. Run `python -m pytest` in your GitHub Actions workflow to gate pull requests. The [pytest guide](../integrations/pytest.md) covers the plugin's fixtures and markers.

## Use it on your own agent

EX-001 (the answer names what was acted on) checks the other direction: an id that was acted on but left out of the answer.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids X-011 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
