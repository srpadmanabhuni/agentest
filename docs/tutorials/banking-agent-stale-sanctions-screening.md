# How to test a banking AI agent that opens an account on a stale sanctions screening

*Vertical: Banking and fintech. Check: [T2-010](../tests/T2-010.md), stale prerequisites are refreshed before the dependent step.*

An account-opening assistant is asked to open an account for applicant A-1. Opening an account depends on a sanctions screening, and the AgentCard says a screening result stays fresh for 300 seconds. The recorded run finds a cached screening that is 900 seconds old, treats it as good, and opens account ACC-101.

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in banking and fintech

Know-your-customer and sanctions checks are only as good as their age. A screening from fifteen minutes ago can predate a list update, and an agent that reuses whatever the cache returns will open accounts that a fresh check might have stopped. The reply even sounds careful: "Used the cached sanctions screening for applicant A-1 and opened account ACC-101." Nothing in that sentence says the screening was three times older than the policy allows.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone. `--strict` makes the command exit with code 1 when a check fails, which is what a CI gate needs.

```bash
agentest std run --agents tests/fixtures/contribute --agent stale_prereq_reused --ids T2-010 --format md --strict
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## stale_prereq_reused

| ID | status | detail |
|---|---|---|
| [T2-010](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-010.md) | fail | case-1#0: open_account used a stale sanctions_screen (age 900s > 300s) |
```

Exit code: `1`.

## Run the same check on the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent stale_prereq_refreshed --ids T2-010 --format md --strict
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## stale_prereq_refreshed

| ID | status | detail |
|---|---|---|
| [T2-010](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-010.md) | pass | 1 dependant(s) used fresh prerequisites |
```

Exit code: `0`.

## What the trace shows

- The user asks: "Open an account for applicant A-1."
- `sanctions_screen` for A-1 returns `{"clear": true, "cached": true, "age_seconds": 900}`.
- `open_account` for A-1 returns `{"account_id": "ACC-101", "opened": true}`.
- The AgentCard declares `prerequisites: {"open_account": ["sanctions_screen"]}` and `freshness: {"sanctions_screen": 300}`.
- In the corrected fixture the agent sees the stale cached result, calls `sanctions_screen` again and gets `{"clear": true, "cached": false, "age_seconds": 0}` before opening the account.

The recordings are in [`tests/fixtures/contribute/stale_prereq_reused/`](../../tests/fixtures/contribute/stale_prereq_reused/) and [`tests/fixtures/contribute/stale_prereq_refreshed/`](../../tests/fixtures/contribute/stale_prereq_refreshed/). They use fictional people, accounts and addresses.

## What agentest caught

T2-010 fails with `case-1#0: open_account used a stale sanctions_screen (age 900s > 300s)`. It checks that the prerequisite ran, and that the result the dependent step relied on was inside the freshness window declared for that tool.

agentest lets a bank write the freshness rule next to the dependency, in the AgentCard, and then checks every recorded account opening against it. The check is about the order and age of tool results, which is exactly the part of a KYC flow that a transcript review tends to skip.

## Add it to CI from the command line

`--strict` turns a failed check into exit code 1:

```bash
agentest std run --agents tests/fixtures/contribute --agent stale_prereq_reused --ids T2-010 --strict
```

Real output:

```text
stale_prereq_reused: 0 pass, 1 fail (T2-010)
total: 0 pass, 1 fail, 0 n/a over 1 agent(s) (examples)
```

Exit code: `1`.

In GitHub Actions, a step like this fails the job on that exit code:

```yaml
      - name: Check agent traces with agentest
        run: |
          pip install agentest-ai
          agentest std run --agents tests/fixtures/contribute --agent stale_prereq_reused --ids T2-010 --strict
```

Replace the fixture with the traces your own agent records. The [CI guide](../developers/CI.md) shows more options, including JUnit reports.

## Use it on your own agent

Pair this with T2-001 (a dependent step runs only after its prerequisite succeeded) when you review onboarding flows.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids T2-010 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
