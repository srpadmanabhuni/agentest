# smolagents import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of smolagents memory steps (`agent.memory.get_full_steps()`, one run per JSON line under `trace`). Importing them
with the `smolagents` dialect gives the same verdicts as the LangGraph example
(`tests/test_smolagents_import.py`).

```shell
agentest std import examples/smolagents_import/native/expense_bot.jsonl \
    --map examples/smolagents_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_smol.otlp.jsonl
agentest std run --otlp build/expense_bot_smol.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

[Two more runs](native/no_tool_calls.jsonl) show when the expense bot needs a tool. It calculates a tip directly
from the two amounts in the question, then looks up the travel limit with `get_policy` in a separate run.
Both finish with an empty `tool_calls` list on the final step. Only the second run has an earlier tool call.

To record your own agent, write one line per run after it finishes, for example:

```python
import json
steps = agent.memory.get_full_steps()          # list of dicts: TaskStep, PlanningStep, ActionStep
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": steps,
        "output": {"final_answer": str(result)}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

What maps where: each ActionStep tool call becomes an `execute_tool` span (its `observations` is the result of the
step's last call, and a step `error` marks that call failed); the `final_answer` tool or a final `action_output`
becomes the reply; model thoughts and plans are not treated as replies. A `CodeAgent` records one `python_interpreter`
call per step with the code as its argument. The importer does not count that wrapper as a tool call: it parses the
code with `ast` (never runs it) and turns each tool the code calls into a tool call (pass `--tools` so declared names
are recognised). The reading is static, one call per call site; add OpenTelemetry spans around the tools (see
[Instrumenting your agent](../../docs/developers/INSTRUMENTING.md)) for evidence of what actually ran. Outputs such as `submitted` / `reimbursed` in the example come from your own system of record,
listed in the mapping file's `observations`.
