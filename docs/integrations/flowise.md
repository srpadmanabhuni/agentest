# How to test Flowise chatflows with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Flowise canvas. Flowise keeps tool calls on each chat message (`usedTools`). A small `file:` adapter maps that export. Flowise's own OpenTelemetry path is metrics only, so there is no first-party GenAI OTLP file to pass to `agentest std run --otlp`.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI:

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs no Flowise install to follow the recorded example.

## 1. Try it on the recorded example

The folder [`examples/flowise_import/`](../../examples/flowise_import/) holds a hand-written recording of the four `expense_bot` episodes used by the [LangGraph example](langgraph.md). The messages follow the Flowise Chat Message API guide, retrieved on 30 Nov 2026. **The file is not an export from a live Flowise chatflow.** From a clone, offline, no API key and no model:

```bash
agentest std import examples/flowise_import/native/expense_bot.jsonl \
    --map examples/flowise_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_flowise.otlp.jsonl
agentest std run --otlp build/expense_bot_flowise.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

`tests/test_flowise_import.py` checks that every default check gives the same verdict as the LangGraph example, including the failure on the reimbursement that skipped the policy check. This is one recorded run, not a verdict on Flowise.

## 2. Judge your own runs

**Export the Chat Message API list.** `GET /chatmessage/{chatflowId}` (with optional `sessionId`) returns the messages of a chatflow. Each assistant message (`role: apiMessage`) may include:

| Field | What the adapter reads |
|---|---|
| `usedTools[].tool` | tool name |
| `usedTools[].toolInput` | arguments (an object, or JSON text) |
| `usedTools[].toolOutput` | result (text or an object) |
| `content` | the assistant reply |
| `agentReasoning[].usedTools` | fallback tool list, used only when the message's own `usedTools` is empty |
| `sessionId` | conversation id, when present |

Wrap each turn as one JSON line `{agent, probe, input, trace, output}` with `trace` set to that turn's messages, then:

```bash
agentest std import my_runs.jsonl --map examples/flowise_import/import/map.json \
    --tools tools.json --service my_flow --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

Copy [`examples/flowise_import/import/map.json`](../../examples/flowise_import/import/map.json) and [`flowise_adapter.py`](../../examples/flowise_import/import/flowise_adapter.py) next to each other and point `observations` at your own final answer and state fields. Write an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` once; `examples/langgraph_import/agents/expense_bot/` is a working pair you can copy.

The steps above follow the Flowise page [Chat Message](https://docs.flowiseai.com/api-reference/chat-message) as retrieved on 30 Nov 2026.

## What this path does not see

- Flowise OpenTelemetry / Monitoring metrics are not traces of tool calls. Passing a metrics export to `agentest std run --otlp` will not show the tools the chatflow used.
- Analytics providers (third-party trace backends) are not read by this adapter.
- `sourceDocuments` from knowledge retrieval are not imported as tool calls.
- The executions API payload is not mapped here; use the Chat Message `usedTools` list.

## Assumptions (not verified on a live export)

These examples are hand-written in the documented message shape. A live recording was not feasible here. Until a live export is checked in:

- One JSON line is one user turn plus its assistant message. A full session dump can be split into turns the same way.
- When both `usedTools` and `agentReasoning[].usedTools` are present, only the message-level list is read, so the same call is not counted twice.
- `toolOutput` is used as the result. A JSON object with a single `text`, `result`, `output` or `content` field is unwrapped to that field's value.

If your export differs, adjust `flowise_adapter.py` rather than the checks.

## See also

- [Instrumenting your agent](../developers/INSTRUMENTING.md)
- [Getting started](../GETTING-STARTED.md)
- The [LangGraph](langgraph.md) example, whose card and tools this recording reuses
