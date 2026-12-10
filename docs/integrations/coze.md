# How to test Coze agents with agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your bot or workflow code. Coze has no built-in import
dialect; a small local adapter maps a recorded Chat API v3 message list. Bring the run's stored
Coze messages, run the catalogue checks, and (optionally) contribute a failing case. Theme: *Bring an
agent trace, contribute a test.*

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone
as in the [install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML. This guide needs **no** `cozepy` install or Coze
API key to follow the recorded example. The sample was written against **Coze Chat API v3 (`cozepy`
0.20.0)**.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** (preferred) | Your service or an OpenTelemetry wrapper around your Coze client already emits GenAI spans | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded Coze chat messages** | You have a run's messages from Coze Chat API v3 (`GET /v3/chat/message/list`) | `agentest std import … --map …` (local adapter) then `std run` |

A complete offline walk-through of the second path is
[`examples/coze_import/`](../../examples/coze_import/)
(`tests/test_coze_import.py` imports the bundled episodes and checks the verdicts).

## Minimum shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Ship an [Agent Card](../developers/AGENT-CARD.md) and an MCP-style `tools.json` (read-only vs
state-changing hints matter for T2/T3/T5).

## Importing recorded Coze messages

Dialect: `file:coze_adapter.py`. Each episode is one JSON object with a `trace` array of Coze Chat
API v3 `Message` dicts (`id`, `conversation_id`, `bot_id`, `chat_id`, `role`, `type`, `content`,
`content_type`). Tool calls are `function_call` messages whose `content` JSON string carries `name`
and `arguments`; tool results are `tool_response` (or `tool_output`) messages; the final reply is an
`answer` message. A mapping file points at observation fields and input labels — see
[`examples/coze_import/import/map.json`](../../examples/coze_import/import/map.json).

```bash
agentest std import examples/coze_import/native/expense_bot.jsonl \
    --map examples/coze_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_coze.otlp.jsonl

agentest std run --otlp build/expense_bot_coze.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### Where the messages come from

Coze's `/v1/conversation/message/list` endpoint returns only `question` and `answer` turns, so tool
calls are not included there. Capture the full chat run instead:

- Poll `/v3/chat/retrieve` until `status == "completed"`, then fetch `GET /v3/chat/message/list`
  with `conversation_id` and `chat_id` (or `coze.chat.messages.list(...)` in `cozepy`).
- Or stream `/v3/chat` (`stream=True`) and keep the `conversation.message.completed` message objects.

Then write one line per run in the shape of
[`examples/coze_import/native/expense_bot.jsonl`](../../examples/coze_import/native/expense_bot.jsonl):
the run input, the message list, and the run `output` with the final answer and the state the run
left behind (`submitted`, `reimbursed`). The recorded log is a hand-written file; CI needs no `cozepy`
install, no network and no model.

What maps where: each `function_call` message becomes an `execute_tool` span paired with the
matching `tool_response` (or `tool_output`) message for its result; each `answer` message becomes an
assistant reply; the run `output.final_answer` is the final answer. Outputs such as
`submitted` / `reimbursed` in the example come from your own system of record, listed in the mapping
file's `observations`.

## What this example deliberately is not

- Not a live model call and not a paid API path.
- Not a second eval framework and not a vendor wrapper — only a local adapter + docs.
- Other framework templates stay out of this folder on purpose. Further adapters are tracked on the
  [adapters wanted](ADAPTERS-WANTED.md) page.

## Next steps

- Authoring a new adapter: [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter)
- Contributing a failing case from your own agent: [CONTRIBUTING.md](../../CONTRIBUTING.md)
