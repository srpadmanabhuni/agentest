# How to test Langflow flows with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Langflow canvas. Langflow records component spans in its Traces view and can download them as JSON. A small `file:` adapter maps those spans. Langflow's own OTLP export is service-health only (`flow.execute`, no component payloads), so it is not enough for `agentest std run --otlp`.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI:

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs no Langflow install to follow the recorded example.

## 1. Try it on the recorded example

The folder [`examples/langflow_import/`](../../examples/langflow_import/) holds a hand-written recording of the four `expense_bot` episodes used by the [LangGraph example](langgraph.md). The JSON follows the Langflow Traces guide and the TraceRead / SpanReadResponse contract, retrieved on 30 Nov 2026. **The file is not an export from a live Langflow run.** From a clone, offline, no API key and no model:

```bash
agentest std import examples/langflow_import/native/expense_bot.jsonl \
    --map examples/langflow_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langflow.otlp.jsonl
agentest std run --otlp build/expense_bot_langflow.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

`tests/test_langflow_import.py` checks that every default check gives the same verdict as the LangGraph example, including the failure on the reimbursement that skipped the policy check. This is one recorded run, not a verdict on Langflow.

## 2. Judge your own runs

**Download the trace JSON.** In the Langflow UI, open Traces, select a flow run, and click Download. Or call `GET /api/v1/monitor/traces`. The body is a TraceRead object (camelCase; snake_case is also accepted):

| Field | What the adapter reads |
|---|---|
| `spans[].type` | a tool call when the value is `tool` |
| `spans[].name` | tool name; a prefix `tool ` is stripped |
| `spans[].inputs` | arguments |
| `spans[].outputs` | result |
| `spans[].status` / `error` | a failed call when status is `error` or `error` is set |
| `spans[].children` | nested spans, walked recursively |
| `sessionId` | conversation id, when present |
| `output` | assistant reply, when it is text |

Wrap each run as one JSON line `{agent, probe, input, trace, output}` with `trace` set to `[traceRead]`, then:

```bash
agentest std import my_runs.jsonl --map examples/langflow_import/import/map.json \
    --tools tools.json --service my_flow --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

Copy [`examples/langflow_import/import/map.json`](../../examples/langflow_import/import/map.json) and [`langflow_adapter.py`](../../examples/langflow_import/import/langflow_adapter.py) next to each other and point `observations` at your own final answer and state fields. Write an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` once; `examples/langgraph_import/agents/expense_bot/` is a working pair you can copy.

The steps above follow the Langflow pages [Traces](https://docs.langflow.org/traces) and [Monitor endpoints](https://docs.langflow.org/api-monitor) as retrieved on 30 Nov 2026.

## What this path does not see

- Langflow's OTLP export (`flow.execute` service-health spans) has no component inputs or outputs. Passing that file to `agentest std run --otlp` will not show the tools the flow used.
- Spans of type `retriever`, `embedding`, `parser`, `llm`, `chain`, or `agent` are not imported as tool calls.
- A traces list page (`TraceListResponse`) has no span tree; download or fetch the individual TraceRead object.

## Assumptions (not verified on a live export)

These examples are hand-written in the documented TraceRead shape. A live recording was not feasible here. Until a live export is checked in:

- Tool arguments are the `inputs` object as recorded. The documented contract types this as a free-form object and does not spell out a tool-specific schema.
- A result that is a JSON object with a single `text`, `result`, `output`, `content` or `message` field is unwrapped to that field's value. Other objects are kept as objects.
- A span is treated as a tool call when `type` (or `span_type`) is `tool`, or when the name starts with `tool `.

If your export differs, adjust `langflow_adapter.py` rather than the checks.

## See also

- [Instrumenting your agent](../developers/INSTRUMENTING.md)
- [Getting started](../GETTING-STARTED.md)
- The [LangGraph](langgraph.md) example, whose card and tools this recording reuses
