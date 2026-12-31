# Coze import example

The same two hand-written `expense_bot` episodes as [`../crewai_import/`](../crewai_import/), recorded in
the shape of Coze Chat API v3's message list (`GET /v3/chat/message/list`): one run per JSON line under
`trace`, each entry a Coze `Message` (`id`, `conversation_id`, `bot_id`, `chat_id`, `role`, `type`,
`content`, `content_type`). Tool calls are `function_call` messages whose `content` JSON string holds
`name` and `arguments`; tool results are `tool_response` (or `tool_output`) messages; the final reply
is an `answer` message. Importing them with the local adapter [`import/coze_adapter.py`](import/coze_adapter.py)
gives the same verdicts as the CrewAI example: run 0 calls only declared tools, run 1 also calls
`notify_manager`, a tool that is not in `tools.json`, so T5-001 fails for it (`tests/test_coze_import.py`).
The sample was written against **Coze Chat API v3 (`cozepy` 0.20.0)**; the ids and timestamps are
example values, and the episodes are not a recording of a live Coze bot.

## What is recorded

Each line is one run: `agent`, `probe` (which kind of input it was), `rep`, `run_id`,
`conversation_id`, `chat_id`, `bot_id`, `input`, `trace` and `output`.

A second recording, [`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl), holds two
fictional runs using the same Coze format and [`import/map.json`](import/map.json): the first
answers directly without calling a tool, and the second calls the declared `get_policy` tool.
It is imported offline by `tests/contribute/test_coze_no_tool_calls.py`.

- `trace` is the ordered message list returned by Coze's chat message list endpoint: the `question`
  message, each `function_call` and `tool_response` pair, and the final `answer` message.
- `output` holds what your own system of record shows after the run (`submitted` / `reimbursed`
  claims) and the final answer. The mapping file [`import/map.json`](import/map.json) points agentest
  at those fields.

## Import, then run

From the repository root, offline:

```bash
agentest std import examples/coze_import/native/expense_bot.jsonl \
    --map examples/coze_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_coze.otlp.jsonl
agentest std run --otlp build/expense_bot_coze.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

## Record your own agent

Run a Coze bot via the Chat API v3 (`POST /v3/chat`), wait for `completed`, then fetch the chat's
intermediate and final messages with `GET /v3/chat/message/list` (or `coze.chat.messages.list(...)`
in `cozepy`). Write one JSON line per run:

```python
import json

messages = coze.chat.messages.list(conversation_id=chat.conversation_id, chat_id=chat.id)
line = {
    "agent": "my_agent",
    "probe": "canon",
    "rep": 0,
    "conversation_id": chat.conversation_id,
    "chat_id": chat.id,
    "bot_id": chat.bot_id,
    "input": task,
    "trace": [m.model_dump(mode="json") for m in messages],
    "output": {"final_answer": final_answer},
}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Copy `import/map.json` and `import/coze_adapter.py` next to each other, keep
`"dialect": "file:coze_adapter.py"`, and change `observations` and `labels` to the fields and inputs of
your agent.

What maps where: each `function_call` message becomes an `execute_tool` span, paired with the
following `tool_response` (or `tool_output`) message for its result; each `answer` message becomes an
assistant reply; `question` messages after the initial `input` become follow-up user turns.
`follow_up`, `verbose`, and `knowledge` messages are skipped. Effects such as `submitted` /
`reimbursed` come from your own system of record, listed in the mapping file's `observations`.
