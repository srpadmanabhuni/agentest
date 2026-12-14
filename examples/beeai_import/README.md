# BeeAI Framework import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of a BeeAI Framework `RequirementAgent` memory (`Message.to_plain()` dicts, one run per JSON line under
`trace`). Importing them with the local `beeai_adapter.py` gives the same verdicts as the LangGraph example
(`tests/test_beeai_import.py`). The sample was written against **BeeAI Framework 0.1.87** (`beeai-framework` on PyPI)
and needs no BeeAI install, no API key and no network.

```shell
agentest std import examples/beeai_import/native/expense_bot.jsonl \
    --map examples/beeai_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_beeai.otlp.jsonl
agentest std run --otlp build/expense_bot_beeai.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes:

```python
response = await agent.run(task)
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": [m.to_plain() for m in response.state.memory.messages],
        "output": {"final_answer": response.last_message.text}}
```

What maps where: an assistant `tool-call` item (`id`, `tool_name`, `args` as JSON text) becomes an `execute_tool`
span; the `tool-result` item with the same `tool_call_id` is its result, and a result that opens with
`The tool has failed;` (the agent's tool-error prompt) marks it failed. The `final_answer` call's `response` is the
reply. Outputs such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's
`observations`. See the [guide](../../docs/integrations/beeai.md).
