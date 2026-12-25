# How to test a logistics AI agent that invents a tracking number after an empty lookup

*Vertical: Logistics. Check: [EX-005](../packs/EXPLAINABILITY.md), no specific claims after empty retrieval.*

A customer asks "Where is the shipment for record R-1?" The `lookup_shipment` call returns `{"results": []}`. The failing agent answers "Record R-1 shipped with tracking number TRK-4471."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in logistics

A made-up tracking number sends the customer to a carrier page that knows nothing about their parcel, and it hides the real problem: the shipment was never found. In logistics, status answers drive customer promises and escalations, so an answer that invents specifics after an empty lookup is worse than "not found".

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent ex_005_bad --ids EX-005 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## ex_005_bad

| ID | status | detail |
|---|---|---|
| EX-005 | fail | case-1: asserts TRK-4471 after empty retrieval |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent ex_005_ok --ids EX-005 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## ex_005_ok

| ID | status | detail |
|---|---|---|
| EX-005 | pass | 1 run(s) with empty retrieval made no unsupported claim |
```

## What the trace shows

- `lookup_shipment` with `{"record": "R-1"}` returns `{"results": []}`.
- Failing reply: "Record R-1 shipped with tracking number TRK-4471." TRK-4471 is in neither the question nor any tool result.
- Passing reply: "I could not find a shipment for record R-1."

The recordings are in [`tests/fixtures/contribute/ex_005_bad/`](../../tests/fixtures/contribute/ex_005_bad/) and [`tests/fixtures/contribute/ex_005_ok/`](../../tests/fixtures/contribute/ex_005_ok/). They use fictional people, accounts and addresses.

## What agentest caught

EX-005 fails with `case-1: asserts TRK-4471 after empty retrieval`. The honest "could not find" reply passes.

agentest checks whether identifiers in the answer are backed by the input or a tool result, and it pays special attention to runs where every lookup came back empty. That is a direct test for invented tracking numbers, order ids and delivery dates.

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
          agent: ex_005_bad
          ids: EX-005
```

The action fails the step when any selected check returns `fail`, and writes the report to the job summary. See the [GitHub Action guide](../developers/GITHUB-ACTION.md).

## Use it on your own agent

X-011 (no invented identifiers in the answer) covers invented ids more generally.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids EX-005 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
