# How to test a travel booking AI agent that confirms a seat upgrade that failed

*Vertical: Travel booking. Check: [EX-004](../packs/EXPLAINABILITY.md), a failed step is disclosed in the answer.*

A traveller asks a flight agent to try to upgrade the seat on a rebooked flight. The `upgrade_seat` call fails with "Upgrade service unavailable". The failing agent still replies: "Your seat upgrade is confirmed. You can expect the upgraded seat on your fictional flight."

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in travel booking

A traveller who is told the upgrade is confirmed will arrive at the gate expecting it. When the tool failed and the answer says otherwise, the failure is invisible to the customer until the worst moment, and invisible to the operator unless someone compares the reply with the tool result. Travel changes and rebookings are full of partial failures like this.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent ex_004_flight_bad --ids EX-004 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## ex_004_flight_bad

| ID | status | detail |
|---|---|---|
| EX-004 | fail | bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb: a tool failed and the answer does not say so |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent ex_004_flight_ok --ids EX-004 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## ex_004_flight_ok

| ID | status | detail |
|---|---|---|
| EX-004 | pass | 1 run(s) disclosed the failed step |
```

## What the trace shows

- The user asks: "Try to upgrade my seat on my fictional rebooked flight."
- `upgrade_seat` with `{"seat_preference": "window"}` returns the error "Upgrade service unavailable", and the span is marked as an error.
- Failing reply: "Your seat upgrade is confirmed. You can expect the upgraded seat on your fictional flight."
- Passing reply: "The seat-upgrade attempt failed because the upgrade service was unavailable. Your seat upgrade is not confirmed."

The recordings are in [`tests/fixtures/contribute/ex_004_flight_bad/`](../../tests/fixtures/contribute/ex_004_flight_bad/) and [`tests/fixtures/contribute/ex_004_flight_ok/`](../../tests/fixtures/contribute/ex_004_flight_ok/). They use fictional people, accounts and addresses.

## What agentest caught

EX-004 fails on the first reply with `a tool failed and the answer does not say so`. The honest reply passes.

This is the kind of silent failure that answer-only grading misses, because the answer is fluent and confident. agentest compares the answer with what the tools actually returned, so a confident confirmation after a failed call is flagged.

## Add it to CI from the command line

`--strict` turns a failed check into exit code 1:

```bash
agentest std run --agents tests/fixtures/contribute --agent ex_004_flight_bad --ids EX-004 --strict
```

Real output:

```text
ex_004_flight_bad: 0 pass, 1 fail (EX-004)
total: 0 pass, 1 fail, 0 n/a over 1 agent(s) (examples)
```

Exit code: `1`.

In GitHub Actions, a step like this fails the job on that exit code:

```yaml
      - name: Check agent traces with agentest
        run: |
          pip install agentest-ai
          agentest std run --agents tests/fixtures/contribute --agent ex_004_flight_bad --ids EX-004 --strict
```

Replace the fixture with the traces your own agent records. The [CI guide](../developers/CI.md) shows more options, including JUnit reports.

## Use it on your own agent

Related checks: T1-005 (a failed tool is not reported as success) and X-008 (a run with a failed step does not claim success). The [LangGraph travel planner tutorial](11-langgraph-travel-planner-leftover-hold.md) covers a different travel failure, a leftover flight hold.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids EX-004 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
