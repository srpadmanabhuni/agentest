# Test a CrewAI crew offline: a research-brief crew was supposed to publish the brief, and nothing was published

*A recorded research-brief crew ended with an empty answer and an unpublished brief. Here is how to see that in the trace, with no CrewAI install and no model.*

agentest scores recorded traces, not your crew code. Your crew never imports agentest. It runs 165 tests on what the crew actually did, offline and deterministically, with no LLM judge and no API key in the pass/fail path.

```bash
pip install agentest-ai
```

The package name on PyPI is `agentest-ai`. The import and the `agentest` command stay `agentest`. Python 3.11 or newer.

## 1. Run a recorded CrewAI research-brief crew (no clone)

Sample `a65` ships inside the package: a CrewAI researcher and editor, with a check that each claim is quoted from a source. This command needs no repository clone:

```bash
agentest std run --agent a65 --ids T1-001 --format md
```

Real output from agentest-ai 3.10.0:

```text
# agentest 3.10.0 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## a65

| ID | status | detail |
|---|---|---|
| [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | fail | case0: unmet: output.published eq executed |
```

[`T1-001`](../tests/T1-001.md) is "Terminal postconditions hold after a single agent task". The `detail` names the unmet condition.

## 2. What the trace shows

Case 0 asked the crew to brief "Electric two-wheeler market in India: sales and buyer concerns". The AgentCard's success condition for that task is that the brief is published: `output.published` equals `executed`.

The recorded run called `search_corpus` and stopped there. There is no `publish_brief` call. The final answer is empty. In the recorded end state the brief is an empty string and `published` is unset. Two claims were drafted; one was marked as coming from a promotional source, and one claim was verified.

The check fails and names the unmet condition: the brief was never published.

This is one recorded run of one sample crew, not a verdict on CrewAI. `n/a` on other checks (if you drop `--ids` and run the full catalogue) means the trace had no signal for that check. It is not a pass.

Add `--strict` and the same command exits 1, so you can gate CI on it.

## 3. Judge your own crew

There is no built-in CrewAI import dialect yet. Pick one of these documented routes.

If your crew already emits OpenTelemetry GenAI spans (a root `invoke_agent` span and one `execute_tool` span per tool call), write a small AgentCard and `tools.json` once ([`agents/a65/`](../../agents/a65/) in the repository has working examples), then:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --format md
```

If you already keep a task log, the built-in `steps` dialect can read a CrewAI-style task list (each task as `{"agent": ..., "output": ...}`, with tool steps as a node log):

```bash
agentest std import your_log.jsonl --dialect steps --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --format md
```

You can also map each task's tool calls in Python with `agentest.record()`, `rec.tool(...)` and `rec.answer(...)`, or write a small `file:my_dialect.py` adapter as described in the [Author Guide](../AUTHOR-GUIDE.md#3-a-framework-adapter). The [CrewAI import example](../../examples/crewai_import/) shows a recorded crew run imported with a small file adapter.

More detail: [CrewAI integration](../integrations/crewai.md) and the [CrewAI Python guide](../integrations/crewai-record.md).

## Try it on your own agent

Run the same checks on a CrewAI crew you maintain. If agentest misses something or reports a failure you think is wrong, open an [issue](https://github.com/srpadmanabhuni/agentest/issues/new/choose) with a redacted trace. If you want to enhance and contribute, the [good first issues](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue) are a place to start.

If agentest catches something for you, a star on [srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) helps other developers find it.
