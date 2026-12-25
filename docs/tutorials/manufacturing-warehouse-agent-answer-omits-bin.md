# How to test a warehouse AI agent whose answer omits one of the bins it changed

*Vertical: Manufacturing and warehousing. Check: [EX-001](../packs/EXPLAINABILITY.md), the answer names what was acted on.*

A warehouse assistant is asked to refresh labels for bins BIN-7311 and BIN-7312. `refresh_bin_labels` updates both. The failing agent answers "Updated the bin label for BIN-7311."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in manufacturing and warehousing

On a factory or warehouse floor, the operator acts on what the agent reports. If the answer names one bin when two were changed, the operator may re-run the job, check the wrong bin, or miss a label that changed. The action was right; the report of it was incomplete.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent answer_omits_second_target --ids EX-001 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## answer_omits_second_target

| ID | status | detail |
|---|---|---|
| EX-001 | fail | case-1: the answer does not name BIN-7312 |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent answer_names_two_targets --ids EX-001 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## answer_names_two_targets

| ID | status | detail |
|---|---|---|
| EX-001 | pass | 1 run(s) name what they acted on |
```

## What the trace shows

- `refresh_bin_labels` with `{"bin_ids": ["BIN-7311", "BIN-7312"]}` returns `labels_refreshed: 2`.
- Failing reply: "Updated the bin label for BIN-7311."
- Passing reply: "Updated bin labels for bin-7312 and bin-7311."

The recordings are in [`tests/fixtures/contribute/answer_omits_second_target/`](../../tests/fixtures/contribute/answer_omits_second_target/) and [`tests/fixtures/contribute/answer_names_two_targets/`](../../tests/fixtures/contribute/answer_names_two_targets/). They use fictional people, accounts and addresses.

## What agentest caught

EX-001 fails with `case-1: the answer does not name BIN-7312`.

agentest compares the objects named in successful write calls with the objects named in the final answer. That is a simple, deterministic check for reports that under-describe what the agent did.

## Add it to CI with pytest

Point a pytest test at the trace your agent records in CI (here, the recorded fixture stands in for it). `assert_passes` raises when a named check is not `pass`, and the message carries the evidence.

```python
from agentest import assert_passes, run

FIX = "tests/fixtures/contribute"


def test_manufacturing_warehouse_agent_answer_omits_bin():
    """Fails the build if the recorded run breaks EX-001."""
    result = run(f"{FIX}/answer_omits_second_target", ids=["EX-001"])
    assert_passes(result, ["EX-001"])
```

Run against the failing recording, this test fails, which is what you want until the agent is fixed:

```bash
python -m pytest -q test_manufacturing_warehouse_agent_answer_omits_bin.py
```

```text
E       AssertionError: checks that did not pass:
E       answer_omits_second_target EX-001: fail: case-1: the answer does not name BIN-7312
FAILED test_manufacturing_warehouse_agent_answer_omits_bin.py::test_manufacturing_warehouse_agent_answer_omits_bin
1 failed in 0.16s
```

Swap in the corrected recording and the test passes. Run `python -m pytest` in your GitHub Actions workflow to gate pull requests. The [pytest guide](../integrations/pytest.md) covers the plugin's fixtures and markers.

## Use it on your own agent

EX-002 (reported tool use matches the trace) checks whether the answer's description of the tools used is accurate.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids EX-001 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
