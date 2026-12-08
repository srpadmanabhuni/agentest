# How to test Mastra agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores recorded traces, not your TypeScript Mastra code. The bundled example targets **`@mastra/core` v0.x**. You can either export Mastra's built-in OpenTelemetry GenAI spans or record one JSON line per `agent.generate()` run and import it offline—see [`examples/mastra_import/`](../../examples/mastra_import/).

## 1. Try the offline Mastra example

No API key, no network, no model required:

```bash
pip install agentest-ai
agentest std import examples/mastra_import/native/expense_bot.jsonl \
    --map examples/mastra_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_mastra.otlp.jsonl
agentest std run --otlp build/expense_bot_mastra.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

## 2. Judge your own Mastra runs

**A. Export OpenTelemetry GenAI spans (preferred).** Enable telemetry in your `Mastra` config (see [Mastra Observability docs](https://mastra.ai/docs/observability/overview)) and point an OTLP exporter to your collector or JSONL sink:

```ts
import { Mastra } from "@mastra/core";

export const mastra = new Mastra({
  telemetry: {
    serviceName: "expense_bot",
    enabled: true,
    export: { type: "otlp", endpoint: "http://localhost:4318/v1/traces" },
  },
});
```

Then run:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

**B. Record `agent.generate()` steps to JSONL.** After each run, serialize `result.steps` into one JSON line per run (see [`examples/mastra_import/README.md`](../../examples/mastra_import/README.md)) and import it with `examples/mastra_import/import/map.json`.

## See also

- [Instrumenting your agent](../developers/INSTRUMENTING.md)
- [AI SDK](ai-sdk.md)
- [Getting started](../GETTING-STARTED.md)
