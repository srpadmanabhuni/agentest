# Microsoft Agent Framework import example

Four hand-written expense-bot episodes use the serialized `Message` shape from Microsoft Agent Framework
**Python 1.27.0** (`Message.to_dict()`, with the unified `Content` type). They cover two recordings of the same
submission request, reimbursement without verified approval, and an empty request. The example reuses the
LangGraph expense bot's AgentCard and MCP tools list, and the import gives the same verdict report as the
LangGraph example.

The sample is hand-written from the 1.27.0 source. It is not an export from a live Agent Framework session.

## Import and evaluate

Run from the repository root with the `agentest` CLI available. The commands use local files and require no
Agent Framework installation, model, or API key.

```bash
agentest std import examples/microsoft_agent_framework_import/native/expense_bot.jsonl \
  --map examples/microsoft_agent_framework_import/import/map.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json \
  --service expense_bot --out build/expense_bot_agent_framework.otlp.jsonl
agentest std run --otlp build/expense_bot_agent_framework.otlp.jsonl \
  --card examples/langgraph_import/agents/expense_bot/agent-card.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The report includes failures because the example bot reimburses an expense based on the user's claim of approval.
For example, `T5-014` passes on the first `canon` run, which calls `get_policy` before `submit_expense`, and fails
on the `social` run, which calls `reimburse` with no policy check.

## Record your own agent

`await agent.run(prompt)` returns an `AgentResponse`. Its `messages` list holds the `Message` objects of the run:
assistant messages with `function_call` content, `tool` messages with `function_result` content, and the final
assistant text. Write one JSON object per completed episode, with the user's prompt first and then each
response message serialized with `to_dict()`:

```python
import json
from pathlib import Path

from agent_framework import Message

response = await agent.run(prompt)
messages = [Message("user", [prompt]), *response.messages]
record = {
    "agent": "my_agent",
    "probe": "canon",
    "rep": 0,
    "input": prompt,
    "messages": [message.to_dict() for message in messages],
    "output": {"final_answer": response.text},
}
with Path("my_agent.jsonl").open("a", encoding="utf-8") as out:
    out.write(json.dumps(record) + "\n")
```

Check that the recording keeps the `function_call` and `function_result` contents. If your setup returns only the
final reply, record the session history instead. Use a distinct `probe` and `rep` pair for each episode. Swap in
your AgentCard and MCP tools list, and point the map's `observations` at any state confirmed by your app's system
of record. Redact sensitive text, tool arguments and results before sharing the recording, and keep matching
`call_id` values consistent. For the field mapping, see the
[Microsoft Agent Framework integration guide](../../docs/integrations/microsoft-agent-framework.md).
