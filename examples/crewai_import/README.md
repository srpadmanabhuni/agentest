# CrewAI import example

The same hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of a CrewAI crew run: one task per line under `trace`, each task with the agent that ran it, the tool steps it
took and its output text. Importing them with the small `file:to_trace.py` adapter gives the same verdicts as the
LangGraph example, except that the second run also calls `notify_manager`, a tool that is not in
`tools.json`, so T5-001 fails for it (`tests/test_crewai_import.py`).

```shell
agentest std import examples/crewai_import/native/support_crew.jsonl \
    --map examples/crewai_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service support_crew --out build/support_crew.otlp.jsonl
agentest std run --otlp build/support_crew.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own crew, write one line per run after it finishes, in the shape of
`native/support_crew.jsonl`: the run input, one task object per task (the agent, a short description, the tool
steps with their arguments and results, and the task's output text), and the run `output` with the final answer
and the state the run left behind (`submitted`, `reimbursed`). The recorded log is a hand-written file; CI needs
no CrewAI install, no network and no model.

What maps where: each task step becomes an `execute_tool` span (its `result` is the step's result, and a step
`error` marks that call failed); the task `output` becomes the reply; the run `output.final_answer` is the final
answer. Outputs such as `submitted` / `reimbursed` in the example come from your own system of record, listed in
the mapping file's `observations`.
