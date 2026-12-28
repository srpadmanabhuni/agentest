# DSPy import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of a DSPy ReAct trajectory (`prediction.trajectory`, one run per JSON line, kept as a one-item `trace` list).
Importing them with the local `dspy_adapter.py` gives the same verdicts as the LangGraph example
(`tests/test_dspy_import.py`). A second fictional recording, [`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl)
(`tests/contribute/test_dspy_no_tool_calls.py`), shows a cycling assistant answering directly with no tool calls
alongside a run that calls a declared tool. The sample was written against **DSPy 3.4.1** and needs no `dspy` install,
no API key and no network.

```shell
agentest std import examples/dspy_import/native/expense_bot.jsonl \
    --map examples/dspy_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_dspy.otlp.jsonl
agentest std run --otlp build/expense_bot_dspy.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes, for example:

```python
import json
result = agent(user_request=task)                  # dspy.ReAct (3.4.x) returns a Prediction
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": [result.trajectory],
        "output": {"final_answer": str(result.process_result)}}   # use your signature's output field
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

What maps where: step `N` of the trajectory (`tool_name_N`, `tool_args_N`, `observation_N`) becomes one `execute_tool`
span in order, with the observation as its result. ReAct's own `finish` step ends the loop and is not a tool call, so
it is skipped. The model's `thought_N` text is not a reply. The reply is the field you record under
`output.final_answer`, because DSPy returns it on the Prediction, not in the trajectory.

What is not visible: DSPy stores a tool exception as the observation text and documents no separate marker, so this
adapter marks no call as failed. From DSPy 3.5, ReAct returns `history` and `termination_reason` instead of
`trajectory`; this example does not read that shape. Outputs such as `submitted` / `reimbursed` come from your own
system of record, listed in the mapping file's `observations`.
