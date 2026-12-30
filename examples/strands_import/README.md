# Strands Agents import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of Strands Agents messages (`agent.messages`, one run per JSON line under `trace`). Importing them with the
local `strands_adapter.py` gives the same verdicts as the LangGraph example (`tests/test_strands_import.py`). The
sample was written against **Strands Agents 1.68.0** (`strands-agents` on PyPI) and needs no `strands` install, no
API key and no network. A second fictional recording, [`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl)
(`tests/contribute/test_strands_no_tool_calls.py`), shows the expense assistant answering directly without calling any
tool alongside a run that calls `get_policy`.

```shell
agentest std import examples/strands_import/native/expense_bot.jsonl \
    --map examples/strands_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_strands.otlp.jsonl
agentest std run --otlp build/expense_bot_strands.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes, for example:

```python
import json
result = agent(task)                                # strands.Agent call; agent.messages is the conversation
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": agent.messages,
        "output": {"final_answer": str(result).strip()}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

`agent.messages` keeps the whole conversation across calls, so use a fresh agent for each run (or record only the
messages added by that run).

What maps where: an assistant `toolUse` block (`name`, `toolUseId`, `input`) becomes an `execute_tool` span. Its
result comes back in a later user message as a `toolResult` block with the same `toolUseId`: the `text` or `json`
content is the result, and `status: "error"` marks the call failed. Assistant `text` blocks become the reply. A user
text equal to the run input is not repeated, and later user text is a follow-up turn. Reasoning, image and document
blocks are not read. Outputs such as `submitted` / `reimbursed` come from your own system of record, listed in the
mapping file's `observations`.
