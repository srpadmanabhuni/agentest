# How to test Google Genkit with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Genkit code. Genkit records every flow, model call and tool call as an
OpenTelemetry span with `genkit:*` attributes, and the Genkit Dev UI keeps each trace on disk. This page shows how to
import those spans with a small local adapter and run the catalogue checks. A complete offline example is
[`examples/genkit_import/`](../../examples/genkit_import/).

The sample was written against **Genkit 1.45.0** (`genkit` on npm; the span attributes below are set in
`js/genkit/src/core/tracing` and the trace shape is `TraceData` in `core/tracing/types.ts`). This guide needs **no**
Genkit install, no API key and no network.

```bash
pip install agentest-ai
```

## Where the run data comes from

When you run a flow under the Genkit developer tools (`genkit start -- <your app>`), the telemetry server saves each
trace as one JSON file in `.genkit/traces/` (named by trace id) and serves it at `GET /api/traces/<traceId>`. The file
is a `TraceData` object: `traceId`, `displayName` and a `spans` map keyed by span id. Each span has `spanId`,
`parentSpanId`, `startTime`, `attributes` and `status`.

| Span | `genkit:metadata:subtype` | Read by the adapter |
|---|---|---|
| the flow you ran (`genkit:isRoot: true`) | `flow` | `genkit:output` is the reply |
| `generate` | `util` | no |
| the model call, e.g. `googleai/gemini-2.5-flash` | `model` | no |
| each tool you defined | `tool.v2` (`tool` in older code) | name, input, result, error |

Every span stores `genkit:name`, a JSON-encoded `genkit:input` and `genkit:output`, and `genkit:state` (`success` or
`error`).

## Recording a Genkit run

After each run, write one JSON line with that trace's spans under `trace`:

```python
import json, pathlib
data = json.loads(pathlib.Path(".genkit/traces", trace_id).read_text())
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": list(data["spans"].values()),
        "output": {"final_answer": reply}}
open("native/my_agent.jsonl", "a").write(json.dumps(line) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

Add to `output` what your own system of record shows after the run (for example a claim that was submitted or paid):
the trace shows that a tool was called, not whether its write took effect.

## Importing and checking

Copy [`import/genkit_adapter.py`](../../examples/genkit_import/import/genkit_adapter.py) and
[`import/map.json`](../../examples/genkit_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:genkit_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/genkit_import/native/expense_bot.jsonl \
    --map examples/genkit_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_genkit.otlp.jsonl

agentest std run --otlp build/expense_bot_genkit.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How spans become a trace

- Spans are read in `startTime` order.
- Each tool span becomes an `execute_tool` span: `genkit:name` is the tool, the decoded `genkit:input` is the
  arguments (a scalar or a list is kept under `value`) and the span id is the call id.
- A tool's result is `output` in its multipart response (`{"output": ..., "content": [...]}`). `genkit:state: "error"`
  marks the call failed, and its result is the span's status message.
- The root flow's `genkit:output` becomes the reply. The run input opens the first user turn.
- Model and `generate` spans are not read: the tool spans and the flow output already carry what the checks use.

## What is and is not visible

- Visible: every tool Genkit ran, its input, its result, whether it failed, and the flow's reply.
- Not visible: whether a write took effect in your system. Record that under `output` and list it in the mapping's
  `observations` (`pending`, `executed`), as the example does.
- Not visible: a tool the model asked for that Genkit never ran (it has no tool span).

The importer is covered by `tests/test_genkit_import.py`: the imported example gives the same verdicts as the LangGraph
example on all checks.

## See also

- [Genkit import example](../../examples/genkit_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
