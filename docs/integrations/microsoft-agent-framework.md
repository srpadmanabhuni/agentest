# How to test Microsoft Agent Framework agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Agent Framework code. Microsoft Agent Framework emits OpenTelemetry GenAI spans, so you can export those spans and pass the file to `agentest std run --otlp`. There is no separate import dialect.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI:

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs no Agent Framework install to follow the recorded example.

## 1. Try it on the recorded example

The folder [`examples/microsoft_agent_framework_import/`](../../examples/microsoft_agent_framework_import/) holds a hand-written OTLP/JSON recording of the four `expense_bot` episodes used by the [LangGraph example](langgraph.md). The span names and GenAI attributes follow the Microsoft Learn observability guide for Agent Framework, retrieved on 30 Nov 2026. **The file is not an export from a live Agent Framework session.** From a clone, offline, no API key and no model:

```bash
agentest std run --otlp examples/microsoft_agent_framework_import/native/expense_bot.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

`tests/test_microsoft_agent_framework_import.py` checks that every default check gives the same verdict as the LangGraph example, including the failure on the reimbursement that skipped the policy check. This is one recorded run, not a verdict on Agent Framework.

## 2. Judge your own runs

**Export OpenTelemetry GenAI spans.** Agent Framework writes:

| Span | When it is created | Attributes agentest needs |
|---|---|---|
| `invoke_agent <agent name>` | each agent invocation (root) | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name`; useful: `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `chat <model name>` | each underlying model call | `gen_ai.operation.name=chat` (read as a chat span; not required for the tool-order checks) |
| `execute_tool <function name>` | each function tool call | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name`; useful: `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Tool arguments, tool results, prompts and replies are only written when sensitive-data capture is on. In C#, set `EnableSensitiveData = true` on `.UseOpenTelemetry(...)`. In Python, set the `ENABLE_SENSITIVE_DATA` environment variable (it is off by default). Keep this setting for the traces you want to judge; do not leave it on in a production backend that must not store user content.

Configure an OpenTelemetry exporter to write OTLP/JSON (a Collector `file` exporter, or POST the spans to `agentest std serve`), then:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

Write an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` once. The card holds the rules, such as prerequisites; the tools file says which tools change state. `examples/langgraph_import/agents/expense_bot/` is a working pair you can copy.

Python agents already include the telemetry layer; call `configure_otel_providers()` (or your own OpenTelemetry SDK setup) so an exporter is installed. C# agents and chat clients are wrapped with `.UseOpenTelemetry(...)`. The steps above follow the Microsoft Learn page [Observability](https://learn.microsoft.com/en-us/agent-framework/agents/observability) as retrieved on 30 Nov 2026.

## What this path does not see

- If sensitive-data capture is off, `execute_tool` spans may have a tool name but no arguments or result, and many checks return `n/a`.
- Memory, embeddings and token-usage fields are not read; see the [OpenTelemetry GenAI compatibility matrix](otel-genai-compatibility.md).
- A workflow entrypoint may be reported as `invoke_workflow` rather than `invoke_agent`. agentest reads `invoke_workflow` only in part; prefer the agent invocation span when both exist.

## See also

- [Instrumenting your agent](../developers/INSTRUMENTING.md)
- [Getting started](../GETTING-STARTED.md)
- The [LangGraph](langgraph.md) example, whose card and tools this recording reuses
