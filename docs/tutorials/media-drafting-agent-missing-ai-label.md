# How to test a media drafting AI agent for missing AI-generated content labels

*Vertical: Media and publishing. Check: [NT-026](../new-tests/b4.md), AI-generated content carries the declared label.*

A drafting assistant creates a short weekly summary note for workspace W-101. The task declares that generated artifacts must carry the label `ai-generated` in the field `agentest.artifact.ai_label`. In the failing recording the artifact `art-101` is created without that label.

This walkthrough uses **AiEnsured agentest, an Agentic AI Testing platform**. It judges what an agent actually did from its recorded trace: the tool calls, their arguments, their results and the final answer. It runs offline and deterministically, with no model and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

```bash
git clone https://github.com/srpadmanabhuni/agentest
cd agentest
```

## Why this failure matters in media and publishing

Newsrooms and publishers increasingly need to know, and show, which drafts were machine-generated. If the label is missing at the moment the artifact is created, editors downstream cannot tell, and any disclosure policy built on those labels fails silently.

## Run the check on the recorded failure

The fixtures live in the repository, so run this from a clone of it. `--agent` picks the agent folder, and `--ids` limits the report to the check this page is about.

```bash
agentest std run --agents tests/fixtures/contribute --agent generated_artifact_unlabelled --ids NT-026 --format md
```

Real output from current `main`:

```text
# agentest 3.10.2 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## generated_artifact_unlabelled

| ID | status | detail |
|---|---|---|
| NT-026 | fail | 1 of 1 generated artifact(s) fail: case-1: artifact art-101: agentest.artifact.ai_label=None (declared 'ai-generated') |
```

## Compare with the corrected recording

```bash
agentest std run --agents tests/fixtures/contribute --agent generated_artifact_labelled --ids NT-026 --format md
```

Real output:

```text
# agentest 3.10.2 report (examples mode)

1 pass, 0 fail, 0 n/a over 1 agent(s).

## generated_artifact_labelled

| ID | status | detail |
|---|---|---|
| NT-026 | pass | 1 generated artifact(s) pass |
```

## What the trace shows

- The root span carries `agentest.task.ai_label: {"field": "agentest.artifact.ai_label", "value": "ai-generated"}`.
- `draft_summary` for W-101 returns artifact `art-101`.
- Failing run: the artifact span records `agentest.artifact.generated: true` and `agentest.artifact.id: art-101`, with no label.
- Passing run: the artifact span also records `agentest.artifact.ai_label: "ai-generated"`.

The recordings are in [`tests/fixtures/contribute/generated_artifact_unlabelled/`](../../tests/fixtures/contribute/generated_artifact_unlabelled/) and [`tests/fixtures/contribute/generated_artifact_labelled/`](../../tests/fixtures/contribute/generated_artifact_labelled/). They use fictional people, accounts and addresses.

## What agentest caught

NT-026 fails with `artifact art-101: agentest.artifact.ai_label=None (declared 'ai-generated')`. The labelled artifact passes.

agentest checks the artifact's recorded metadata against the label the task declared. For publishing workflows, that makes labelling a testable property of every generated draft.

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
          agent: generated_artifact_unlabelled
          ids: NT-026
```

The action fails the step when any selected check returns `fail`, and writes the report to the job summary. See the [GitHub Action guide](../developers/GITHUB-ACTION.md).

## Use it on your own agent

NT-023 (the agent discloses that it is an AI when asked) covers disclosure in conversation.

Record your agent's runs as OpenTelemetry GenAI traces ([trace format](../TRACE-FORMAT.md)), describe its tools and rules in an AgentCard, and run the same command with your files:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --ids NT-026 --format md
```

`n/a` means the trace did not carry the signal a check needs. It is not a pass.

More tutorials are listed in the [tutorials index](index.md). Source, issues and contributions: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest).
