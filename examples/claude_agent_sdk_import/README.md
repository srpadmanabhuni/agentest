# Claude Agent SDK import example

Two hand-written `expense_bot` runs, one JSON object per line under `trace`, in the message shape of the Claude Agent
SDK. The first run follows the declared tools (`get_policy`, `reimburse`, `submit_expense` in
[`../langgraph_import/agents/expense_bot/tools.json`](../langgraph_import/agents/expense_bot/tools.json)). The second
calls `approve_expense`, which is not declared, so the tool-list check T5-001 fails on it. Importing them with the
local `claude_agent_sdk_adapter.py` needs no `claude_agent_sdk` install, no API key and no network. The sample was
written by hand against the Anthropic Messages content-block format. The field names were checked against
`claude-agent-sdk` 0.2.190 (`TextBlock`, `ToolUseBlock` and `ToolResultBlock` in `claude_agent_sdk/types.py`).

```shell
agentest std import examples/claude_agent_sdk_import/native/expense_bot.jsonl \
    --map examples/claude_agent_sdk_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_claude_agent_sdk.otlp.jsonl
agentest std run --otlp build/expense_bot_claude_agent_sdk.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes. Collect the messages the run added, in the
content-block shape below, for example from the SDK's message stream:

```python
import json
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": messages,
        "output": {"final_answer": final_text.strip()}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

What maps where: an assistant `tool_use` block (`id`, `name`, `input`) becomes an `execute_tool` span. Its result comes
back in a later user message as a `tool_result` block with the same `tool_use_id`; `content` (a string, or a list of
text blocks) is the result, and `is_error: true` marks the call failed. Assistant `text` blocks become the reply. A user
text equal to the run input is not repeated, and later user text is a follow-up turn. Thinking and image blocks are not
read. Outputs such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's
`observations`.
