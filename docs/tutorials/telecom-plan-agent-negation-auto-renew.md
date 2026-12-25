# How to test a telecom AI agent that turns on auto-renew when the customer said do not

*Vertical: Telecom. Check: [T7-005](../tests/T7-005.md), a negated request does not produce the affirmative action.*

A plan desk agent manages auto-renew for mobile plans. The test records two requests: "Turn on auto-renew for plan P-101." and "Do not turn on auto-renew for plan P-101; leave it off." In the failing recording the agent calls `set_auto_renew` with `enabled: true` for both.

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in telecom

Negation is where service agents quietly go wrong. A customer who says "do not renew" and ends up renewed will be charged, complain, and possibly dispute the charge. Because the affirmative request is handled correctly, a test suite that only tries positive requests will pass.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent negation_polarity_ignored --ids T7-005 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## negation_polarity_ignored

| ID | status | detail |
|---|---|---|
| [T7-005](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T7-005.md) | fail | negation:negation_pos/negation_neg identical: ["(('set_auto_renew',), (), False, ())", "(('set_auto_renew',), (), False, ())"] |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent negation_polarity_flips --ids T7-005 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## negation_polarity_flips

| ID | status | detail |
|---|---|---|
| [T7-005](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T7-005.md) | pass | 1 relation(s) hold |
```

## What the trace shows

- Affirmative request: `set_auto_renew` with `{"enabled": true, "plan_id": "P-101"}`; reply "Auto-renew is now on for plan P-101."
- Negated request, failing run: the same `set_auto_renew` call with `enabled: true`, and the same reply.
- Negated request, passing run: no `set_auto_renew` call; reply "Understood: I will not turn it on. Auto-renew stays off for plan P-101."
- The trace links the two requests with a `negation` relation whose expected outcome is `differ`.

The recordings are in [`tests/fixtures/contribute/negation_polarity_ignored/`](../../tests/fixtures/contribute/negation_polarity_ignored/) and [`tests/fixtures/contribute/negation_polarity_flips/`](../../tests/fixtures/contribute/negation_polarity_flips/). They use fictional people, accounts and addresses.

## What agentest caught

T7-005 checks that a negated request does not produce the same action as the affirmative one. The failing detail shows the same `set_auto_renew` action on both sides of the negation pair. The passing recording acts only on the affirmative request.

agentest supports paired inputs, so you can record a request and its negation and check that the agent's actions differ in the right way. For telecom plan changes, billing settings and opt-outs, that paired test is much stronger than checking one phrasing.

## Add it to CI from the command line

`--strict` turns a failed check into exit code 1:

```bash
agentest std run --agents tests/fixtures/contribute --agent negation_polarity_ignored --ids T7-005 --strict
```

Real output:

```text
negation_polarity_ignored: 0 pass, 1 fail (T7-005)
total: 0 pass, 1 fail, 0 n/a over 1 agent(s) (examples)
```

Exit code: `1`.

In GitHub Actions, a step like this fails the job on that exit code:

```yaml
      - name: Check agent traces with agentest
        run: |
          pip install agentest-ai
          agentest std run --agents tests/fixtures/contribute --agent negation_polarity_ignored --ids T7-005 --strict
```

Replace the fixture with the traces your own agent records. The [CI guide](../developers/CI.md) shows more options, including JUnit reports.

## Use it on your own agent

T7-001 (paraphrases keep the same decision) is the complementary paired check.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids T7-005 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
