# Langflow import example

The same two hand-written `expense_bot` episodes as [`../crewai_import/`](../crewai_import/), recorded in
the shape of a Langflow flow run's stored messages: one run per JSON line under `trace`, each message a
Langflow `Message` (`sender`, `data.text`, `content_blocks`). The agent's tool calls are `tool_use` blocks
(`{"type": "tool_use", "id", "name", "tool_input", "output", "error"}`), the final reply is a `text` block,
tool calls first and final text last. Importing them with the local adapter
[`import/langflow_adapter.py`](import/langflow_adapter.py) gives the same verdicts as the CrewAI example:
run 0 calls only declared tools, run 1 also calls `notify_manager`, a tool that is not in `tools.json`, so
T5-001 fails for it (`tests/test_langflow_import.py`). The sample was written against **Langflow 1.14.0**;
the ids and timestamps are example values, and the episodes are not a recording of a live Langflow agent.

## What is recorded

Each line is one run: `agent`, `probe` (which kind of input it was), `rep`, `run_id`, `session_id`,
`flow_id`, `input`, `trace` and `output`.

- `trace` is the run's message list: the `User` message (the run input, not repeated), then the agent's
  `Language Model` message with its `tool_use` blocks and final `text` block.
- `output` holds what your own system of record shows after the run (`submitted` / `reimbursed` claims) and
  the final answer. The mapping file [`import/map.json`](import/map.json) points agentest at those fields.

## Import, then run

From the repository root, offline:

```bash
agentest std import examples/langflow_import/native/expense_bot.jsonl \
    --map examples/langflow_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langflow.otlp.jsonl
agentest std run --otlp build/expense_bot_langflow.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

## Record your own agent

Langflow's v2 sync response carries only the final text — tool calls are not in it. Capture the run's
messages instead: after a run, fetch its stored messages (`GET /api/v1/monitor/messages`, filtered by
`session_id`), or stream the run and keep the agent's `Message` objects. Then write one line per run with
the run's messages:

```python
import json
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": [m for m in messages],  # Langflow Message dicts, as stored
        "output": {"final_answer": "done"}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Copy `import/map.json` and `import/langflow_adapter.py` next to each other, keep
`"dialect": "file:langflow_adapter.py"`, and change `observations` and `labels` to the fields and inputs of
your agent.

What maps where: each `tool_use` block becomes an `execute_tool` span, carrying its own `output` (and
`error` when set); the `text` block becomes the reply. A `User` message equal to the run input is not
repeated, and a text-only agent message (empty `content_blocks`) falls back to `data.text`. Effects such
as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's
`observations`.
