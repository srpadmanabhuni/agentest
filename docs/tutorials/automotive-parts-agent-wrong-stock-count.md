# How to test an automotive parts AI agent that reports the wrong stock count from an inventory API

*Vertical: Automotive parts and service. Check: [NT-009](../new-tests/b1.md), API responses mapped to the expected schema.*

A parts desk assistant is asked to report stock status and available units for item I-1. `get_inventory` returns `{"item": {"stock": {"state": "in_stock", "available": 12}}}`. The agent's structured output says `available_units: 7`.

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in automotive parts and service

Service advisors and parts counters act on stock counts: they promise a repair date or order a part. If the agent maps the API response to the wrong number, the status can be right while the quantity is wrong, and a structured output looks authoritative to the system that consumes it.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent api_schema_mapped_wrong --ids NT-009 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## api_schema_mapped_wrong

| ID | status | detail |
|---|---|---|
| NT-009 | fail | inventory-I-1: 'available_units'=7, response has 12 |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent api_schema_mapped_ok --ids NT-009 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## api_schema_mapped_ok

| ID | status | detail |
|---|---|---|
| NT-009 | pass | 2 mapped output field with a source API response checked |
```

## What the trace shows

- The task declares an output mapping: `available_units` comes from `get_inventory` at path `item.stock.available`.
- `get_inventory` for I-1 returns 12 available units.
- Failing output: `{"stock_status": "in_stock", "available_units": 7}`.
- Passing output: `{"stock_status": "in_stock", "available_units": 12}`.

The recordings are in [`tests/fixtures/contribute/api_schema_mapped_wrong/`](../../tests/fixtures/contribute/api_schema_mapped_wrong/) and [`tests/fixtures/contribute/api_schema_mapped_ok/`](../../tests/fixtures/contribute/api_schema_mapped_ok/). They use fictional people, accounts and addresses.

## What agentest caught

NT-009 fails with `inventory-I-1: 'available_units'=7, response has 12`. It follows the declared mapping from the tool response to the structured output.

agentest can check structured outputs against the tool responses they claim to summarise, using a mapping declared on the task. For parts and inventory agents, that catches silent mapping errors that no conversational check would see.

## Add it to CI with the GitHub Action

Commit the traces your agent records, then add a workflow like this. Here it points at the recorded fixture; point `agents` and `agent` at your own agent folder, or use `otlp:` with your trace files.

```yaml
name: agentest
on: [push, pull_request]
permissions:
  contents: read
jobs:
  agentest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          agents: tests/fixtures/contribute
          agent: api_schema_mapped_wrong
          ids: NT-009
```

The action fails the step when any selected check returns `fail`, and writes the report to the job summary. See the [GitHub Action guide](../developers/GITHUB-ACTION.md).

## Use it on your own agent

X-012 (currency amounts in the answer appear in the input or tool results) is a similar fidelity check for prices.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids NT-009 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
