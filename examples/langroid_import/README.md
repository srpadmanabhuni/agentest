# Langroid import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of Langroid's message history (`agent.message_history`, one run per JSON line under `trace`). Importing them
with the local `langroid_adapter.py` gives the same verdicts as the LangGraph example
(`tests/test_langroid_import.py`). The sample was written against **Langroid 0.70.7** (`langroid` on PyPI) and needs
no `langroid` install, no API key and no network.

The separate [`no_tool_calls.jsonl`](native/no_tool_calls.jsonl) fixture adds a direct answer and a declared `get_policy`
lookup. Its offline regression test is `tests/contribute/test_langroid_no_tool_calls.py`.

```shell
agentest std import examples/langroid_import/native/expense_bot.jsonl \
    --map examples/langroid_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langroid.otlp.jsonl
agentest std run --otlp build/expense_bot_langroid.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes, for example:

```python
import json
result = task.run(prompt)                     # langroid Task; returns a ChatDocument or None
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": prompt,
        "trace": [m.model_dump(mode="json") for m in agent.message_history],
        "output": {"final_answer": result.content if result else ""}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Use a fresh agent for each run, because `agent.message_history` keeps the conversation.

**Tool mode matters.** This example is recorded with the LLM API's own tools: `ChatAgentConfig(use_tools=False,
use_functions_api=True)`. Then an assistant message carries `tool_calls` (name, `arguments` as a dict, an id) and a
`tool` message carries the result with the same `tool_call_id`. Langroid's default is `use_tools=True`, its own
`ToolMessage` mechanism, where the model writes the call into the message text (identified by a `request` field).
This adapter does not parse that text, so use the API tools mode, or export OpenTelemetry spans instead.

What maps where: each `tool_calls` entry becomes an `execute_tool` span, with the `tool` message of the same
`tool_call_id` as its result. An older single `function_call` is paired with the `function` message of the same
`name`. Assistant `content` becomes the reply (`None` means the model returned only calls). A user text equal to the
run input is not repeated, and `system` messages are skipped.

What is not visible: `LLMMessage` has no field that marks a tool call as failed, so this adapter marks none. Outputs
such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's `observations`.
