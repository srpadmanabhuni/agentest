# How to test Dify apps with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Dify app graph. Dify can export an OpenTelemetry trace for each finished app or Agent run, but those spans do not use the `execute_tool` / `invoke_agent` names agentest reads directly. A small `file:` adapter maps them.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI:

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs no Dify install to follow the recorded example.

## 1. Try it on the recorded example

The folder [`examples/dify_import/`](../../examples/dify_import/) holds a hand-written recording of the four `expense_bot` episodes used by the [LangGraph example](langgraph.md). The span names and attributes follow the Dify OpenTelemetry provider guide, retrieved on 30 Nov 2026 (the provider shipped in Dify 1.20.0). **The file is not an export from a live Dify run.** From a clone, offline, no API key and no model:

```bash
agentest std import examples/dify_import/native/expense_bot.jsonl \
    --map examples/dify_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_dify.otlp.jsonl
agentest std run --otlp build/expense_bot_dify.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

`tests/test_dify_import.py` checks that every default check gives the same verdict as the LangGraph example, including the failure on the reimbursement that skipped the policy check. This is one recorded run, not a verdict on Dify.

## 2. Judge your own runs

**Export Dify's OpenTelemetry traces.** In the Monitoring page of the app or Agent, open Tracing app performance, set the endpoint to an OpenTelemetry Collector that accepts OTLP/HTTP (usually port 4318), and save a file of the traces (a Collector `file` exporter, or POST them to `agentest std serve` after mapping). Dify sends OTLP over HTTP, not gRPC. For Agents, and for workflows that use a new Agent node, turn on Capture content or `input.value` and `output.value` arrive empty.

Each finished run is one trace:

| Span | When it is created | Attributes the adapter reads |
|---|---|---|
| `workflow` (or `message` for chat and Agent apps) | the run (root) | `dify.span.kind`, `input.value`, `output.value`, `dify.workflow_run_id` / `dify.message_id`, `gen_ai.session.id` |
| `<type>_<title>`, such as `tool_get_policy` | each node | `dify.span.kind` (`tool`, `llm`, `retriever`, `agent`, or `chain`); for a tool node, `input.value` (arguments) and `output.value` (result) as JSON text |
| `llm_…` | a model-calling node | `dify.span.kind=llm`, `gen_ai.request.model`; not imported as a tool call |

If a span also carries `gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result` or `gen_ai.span.kind=TOOL` (the internal node parser, a different pipeline), the adapter reads those too, and prefers them over `input.value` / `output.value` when both are present.

Wrap each run as one JSON line `{agent, probe, input, trace, output}` with `trace` set to that run's span list, then:

```bash
agentest std import my_runs.jsonl --map examples/dify_import/import/map.json \
    --tools tools.json --service my_app --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

Copy [`examples/dify_import/import/map.json`](../../examples/dify_import/import/map.json) and [`dify_adapter.py`](../../examples/dify_import/import/dify_adapter.py) next to each other and point `observations` at your own final answer and state fields. Write an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` once; `examples/langgraph_import/agents/expense_bot/` is a working pair you can copy.

The steps above follow the Dify page [Integrate with OpenTelemetry](https://docs.dify.ai/en/cloud/use-dify/monitor/integrations/integrate-opentelemetry) as retrieved on 30 Nov 2026.

## What this path does not see

- The Service API list of workflow logs is a run-level summary (status, tokens, step count). A finished run's node-level log is not available through that API, so this adapter does not read it.
- If Capture content is off on an Agent run, tool arguments and results are empty and many checks return `n/a`.
- Knowledge-retrieval spans (`dify.span.kind=retriever`, `retrieval.query`, `retrieval.document`) and LLM token-usage fields are not read as tool calls; see the [OpenTelemetry GenAI compatibility matrix](otel-genai-compatibility.md).
- Passing a raw Dify OTLP file to `agentest std run --otlp` without this adapter will not see the tool calls, because the spans are not named `execute_tool`.

## Assumptions (not verified on a live export)

These examples are hand-written in the documented span shape. A live recording was not feasible here. Until a live export is checked in:

- Tool arguments are assumed to be the JSON object in `input.value` (or `gen_ai.tool.call.arguments` when that is set). The documented guide does not spell out the exact JSON schema of a Tool node's input.
- A result that is a JSON object with a single `text`, `result`, `output` or `content` field is unwrapped to that field's value. Other objects are kept as objects.
- A span is treated as a tool call when `dify.span.kind` or `gen_ai.span.kind` is `tool` (any case), when `gen_ai.tool.name` or the tool call attributes are set, or when the span name starts with `tool_`.

If your export differs, adjust `dify_adapter.py` rather than the checks.

## See also

- [Instrumenting your agent](../developers/INSTRUMENTING.md)
- [Getting started](../GETTING-STARTED.md)
- The [LangGraph](langgraph.md) example, whose card and tools this recording reuses
