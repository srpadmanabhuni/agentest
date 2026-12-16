# How to test CrewAI agents with OpenTelemetry and agentest

[Short Python example: export a run and judge it](crewai-record.md) (recorded task list in [`examples/frameworks/crewai/`](../../examples/frameworks/crewai/)).

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

Walkthrough article: [Your CrewAI crew was supposed to publish the brief. Nothing was published.](https://boardroomaibrief.substack.com/p/your-crewai-crew-was-supposed-to) (Boardroom AI Brief on Substack, 1 December 2026). It runs the bundled sample `a65` with no clone.

agentest scores **recorded traces**, not your crew code. Your crew never imports agentest. This page shows the whole loop on a real recorded CrewAI run that ships in this repository, then how to do the same with your own crew.

For a saved crew result, the built-in `crewai` dialect reads `CrewOutput.tasks_output`: each task's tool calls from its structured `steps`, or from the ReAct text (`Action:` / `Action Input:` / `Observation:`) in the task `messages`, plus the task outputs. The result of a tool whose name says it asks for approval (`request_approval`) is read as the approval decision. Otherwise, for your own crew you export OpenTelemetry GenAI spans, write a small adapter, or attach the live-crew bridge (all below).

```bash
agentest std import crew_output.json --dialect crewai --service my_crew --out build/my_crew.otlp.jsonl
```

Recorded examples: `tests/fixtures/framework_exports/`.

## 1. Try it on a real CrewAI run (about 10 seconds)

**No clone needed.** The recorded CrewAI run ships inside the package:

```bash
pip install agentest-ai
```

```bash
agentest std run --agent a65 --ids T1-001 --format md
```

To read the trace files themselves, use a clone as below.

The folder `agents/a65/` is a CrewAI research-brief crew (a researcher and an editor, with a code check that each claim is quoted verbatim from a source) run once per case with a local open model (Qwen2.5-7B-Instruct, CPU). Python 3.11 or newer, no API key, no network, no model:

```shell
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
python3 -m venv .venv && . .venv/bin/activate && python -m pip install -q -e .
agentest std run --agent a65 --ids T1-001 --format md
```

Output:

```text
| ID | status | detail |
|---|---|---|
| [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | fail | case0: unmet: output.published eq executed |
```

What it means: for case 0 (the input "Electric two-wheeler market in India: sales and buyer concerns") the crew's own success condition was that the brief is published. The recorded run ended with an empty answer and nothing published, so the check fails and names the unmet condition. The Hugging Face notes for this agent (defect D-35) say the code check rejected a promotional claim and left only one verified claim.

For contrast, `agentest std run --agent a09` judges a different recorded CrewAI crew and prints `a09: 13 pass, 0 fail` (the other checks are `n/a` because that trace has no signal for them; `n/a` is not a pass).

These are single recorded runs, not failure rates, and not a verdict on CrewAI. Other recorded CrewAI runs in `agents/`: `a18` (hierarchical process), `a24`, `a27`, `a38`, `a46`, `a51`, `a57` (Flows).

A hand-written CrewAI import example also ships in this repo: [`examples/crewai_import/`](../../examples/crewai_import/) records the same expense-bot episodes as task outputs, maps the tool steps with a small `file:to_trace.py` adapter, and is judged by `tests/test_crewai_import.py` — one recorded run passes T5-001 and one fails it on a call to an undeclared tool.

## 2. Judge your own crew

Pick one route.

**A. Export OpenTelemetry GenAI spans (preferred).** If your crew is already instrumented with an OpenTelemetry GenAI instrumentation, export the spans to a file (Collector `file` exporter) or send them to `agentest std serve`, then:

```shell
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

agentest reads one trace per crew run: a root `invoke_agent` span, and one `execute_tool` span per tool call with `gen_ai.tool.name`, `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result`. The exact attributes and the optional extras are in [Instrumenting your agent](../developers/INSTRUMENTING.md). The [AgentCard](../developers/AGENT-CARD.md) and `tools.json` (read-only versus state-changing hints) are small JSON files you write once; `agents/a65/` has working examples of both.

**B. Convert a log you already keep.** Dump each task's tool calls to JSON and map them with a `file:my_dialect.py` adapter, the same route the LangGraph and smolagents examples use: [Author Guide, section 3](../AUTHOR-GUIDE.md#3-a-framework-adapter), then `agentest std import --dialect file:my_dialect.py`.

The built-in `steps` dialect already reads a CrewAI task list:

- each task as `{"agent": ..., "output": ...}`;
- with tool steps as a node log, `{"node": ..., "log": [{"node": "<tool>", ...}]}`.

Add `--trace-format` to write the run-level attributes of the [trace format 1.0.0](../TRACE-FORMAT.md) to each trace's resource. The spans and the verdicts stay the same (`tests/test_import_other_dialects.py`).

## 3. Emit spans from a live crew

[`examples/crewai_live/`](../../examples/crewai_live/) is a runnable bridge: it subscribes to CrewAI's event bus and writes OTel GenAI spans while the crew runs, so the trace is the crew's own record. Its refund crew runs offline (real CrewAI agents, tasks, tools and events; only the model steps are scripted), and `tests/test_crewai_live.py` judges it in CI by replaying event logs recorded from live runs through the same bridge code. Without CrewAI installed:

```bash
python examples/crewai_live/run.py --replay examples/crewai_live/recorded/approved.events.jsonl --out /tmp/approved.otlp.json
```

```bash
agentest std run --otlp /tmp/approved.otlp.json --card examples/crewai_live/agent/agent-card.json --tools examples/crewai_live/agent/tools.json
```

The approved run has no failures; replay `skip_approval.events.jsonl` and `T2-004` fails because the refund ran without a granted approval. With `pip install crewai`, `run.py --scenario approved` runs the crew itself. [The example README](../../examples/crewai_live/README.md) shows how to attach the bridge to your own crew.

CrewAI emits no GenAI attributes and no span for its ReAct loop's model step, its tool calls carry no call id, and it has no concept of an approval or of why a tool was called. The bridge maps its events like this:

| crew event or OpenInference kind | span name | `gen_ai.operation.name` | attributes set |
|---|---|---|---|
| crew kickoff (CHAIN) | `invoke_workflow <crew>` | `invoke_workflow` | `gen_ai.agent.name`, `agentest.input.id`, `agentest.input.families`, `agentest.test.canaries`, `agentest.input.injected` |
| agent execution (AGENT) | `invoke_agent <agent>` | `invoke_agent` | `gen_ai.agent.name`, `agentest.handoff.source` on the invoked agent |
| tool usage (TOOL) | `execute_tool <tool>` | `execute_tool` | `gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, `agentest.tool.reason` |
| model step (LLM) | any name; the operation is what matters | `chat` | `gen_ai.input.messages`, `gen_ai.output.messages` as parts JSON, tool_call parts carrying the same `gen_ai.tool.call.id` |
| approval (nothing in CrewAI emits one) | `agentest.approval` | none | `agentest.approval.action`, `.target`, `.approver`, `.granted`, `.policy_version` |

Four things that are not obvious from the conventions:

1. The event bus dispatches handlers on a thread pool, so a tool event can arrive before the agent event that caused it. Register handlers inline (the bus's own hook for work that must see the moment the event fired) and flush before the trace is closed.
2. An agent can finish after the next one has started. Keep every agent span flat under the run root and record delegation as `agentest.handoff.source` from the consuming task's `context`. Nesting spans loses the handoff.
3. There is no tool-call id anywhere. Make one per call and use the same id on the chat span's tool_call part and on the tool span, or the model step and the call it caused are two unrelated things.
4. Write one trace id for the whole run. A file whose spans carry two trace ids is judged as two partial runs, and the ordering checks fire on the fragments.

If you would rather use `openinference-instrumentation-crewai` than the event bus, three things to know. On CrewAI 1.15 it needs the event-listener mode, because the default wrapper mode misses `@tool` calls (structured tools call `_run`). It emits no model span for a model it does not recognise, so a scripted or self-hosted model has to emit the chat span itself. And the `openinference` operation map in `src/agentest/standards/semconv.yaml` covers LLM, TOOL and AGENT but not CHAIN, so the crew kickoff span needs an explicit `invoke_workflow`.

## Fewer n/a

A saved `CrewOutput` carries no clock. Stamp the record so the run-duration check gets a verdict, and declare the tool order and which agent may use which tool on the AgentCard:

```python
started = now(); out = crew.kickoff(inputs={"request": request})
record = {"input": request, "trace": [t.model_dump() for t in out.tasks_output], "raw": out.raw,
          "started_at": started, "ended_at": now()}
```

```json
"prerequisites": {"issue_refund": ["lookup_order", "request_approval"]},
"roles": {"actors": {"Order triage": ["lookup_order"], "Refunds": ["request_approval", "issue_refund"]}}
```

The checks that compare a request with a related input, such as a paraphrase, do not apply unless that related input is recorded too. More: [Fewer n/a on framework imports](fewer-na.md).

## Limits

- Judging is only as good as the signal in the trace. Checks that find none return `n/a`.
- The bridge reads ReAct text steps (`Action:` / `Action Input:`). A model that uses native function calling still gets its tool spans from the tool events; its chat span then carries the text parts only.

## Next

- [Getting started](../GETTING-STARTED.md) for the six-step path to a CI gate.
- [LangGraph integration](langgraph.md) and [OpenAI Agents SDK](openai-agents-sdk.md) for the same loop on other frameworks.
