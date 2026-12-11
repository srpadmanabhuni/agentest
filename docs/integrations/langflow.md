# How to test Langflow agents with agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your flow code. Langflow has no built-in import dialect; a small
local adapter maps a recorded flow run's messages. Bring the run's stored `Message` objects, run the
catalogue checks, and (optionally) contribute a failing case. Theme: *Bring an agent trace, contribute a
test.*

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs **no** Langflow install to follow the
recorded example. The sample was written against **Langflow 1.14.0**.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** (preferred) | Your flow (or an OpenTelemetry instrumentation around it) already emits GenAI spans | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded flow-run messages** | You have a run's stored Langflow `Message` objects | `agentest std import … --map …` (local adapter) then `std run` |

A complete offline walk-through of the second path is
[`examples/langflow_import/`](../../examples/langflow_import/)
(`tests/test_langflow_import.py` imports the bundled episodes and checks the verdicts).

## Minimum shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Ship an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` (read-only vs
state-changing hints matter for T2/T3/T5).

## Importing recorded Langflow messages

Dialect: `file:langflow_adapter.py`. Each episode is one JSON object with a `trace` array of Langflow
`Message` dicts. A message carries `sender` (`User` or `Language Model`), its text in `data.text`, and
`content_blocks`: the agent's tool calls are `tool_use` blocks (`{"type": "tool_use", "id", "name",
"tool_input", "output", "error"}`) and its final reply is a `text` block, tool calls first and final text
last. A mapping file points at observation fields and input labels — see
[`examples/langflow_import/import/map.json`](../../examples/langflow_import/import/map.json).

```bash
agentest std import examples/langflow_import/native/expense_bot.jsonl \
    --map examples/langflow_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langflow.otlp.jsonl

agentest std run --otlp build/expense_bot_langflow.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### Where the messages come from

Langflow's v2 sync response (`POST /api/v2/workflows`, `mode: sync`) carries only the final text — tool
calls are not in it. Capture the run's messages instead:

- Fetch the stored messages after a run: `GET /api/v1/monitor/messages`, filtered by `session_id` (messages
  are stored per session in Langflow's database).
- Or stream the run (`mode: stream`) and keep the agent's `Message` objects from the stream.

Then write one line per run in the shape of
[`examples/langflow_import/native/expense_bot.jsonl`](../../examples/langflow_import/native/expense_bot.jsonl):
the run input, the message list, and the run `output` with the final answer and the state the run left
behind (`submitted`, `reimbursed`). The recorded log is a hand-written file; CI needs no Langflow install,
no network and no model.

What maps where: each `tool_use` block becomes an `execute_tool` span (its `output` is the span's result,
and a set `error` marks that call failed); the `text` block becomes the reply; the run
`output.final_answer` is the final answer. Outputs such as `submitted` / `reimbursed` in the example come
from your own system of record, listed in the mapping file's `observations`.

## What this example deliberately is not

- Not a live model call and not a paid API path.
- Not a second eval framework and not a vendor wrapper — only a local adapter + docs.
- Other framework templates stay out of this folder on purpose. Further adapters are tracked on the
  [adapters wanted](ADAPTERS-WANTED.md) page.

## Next steps

- Authoring a new adapter: [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter)
- Contributing a failing case from your own agent: [CONTRIBUTING.md](../../CONTRIBUTING.md)
