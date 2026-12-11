# AG-UI / CopilotKit import example

Three hand-written `expense_bot` runs recorded as AG-UI event streams (one run per JSON line under `trace`), the
protocol CopilotKit speaks between its UI and its runtime. Importing them with the local `file:ag_ui.py` adapter
maps the text-message and tool-call events to agentest spans. The second run calls `notify_manager`, a tool that is
not in `tools.json`, so `T5-001` fails for it while the first run passes the same check
(`tests/test_ag_ui_import.py`). The sample was written against the **AG-UI protocol 1.0** event schema
([docs.ag-ui.com/concepts/events](https://docs.ag-ui.com/concepts/events)) and needs no `ag_ui` package, no API key
and no network.

```shell
agentest std import examples/ag_ui_import/native/expense_bot.jsonl \
    --map examples/ag_ui_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_ag_ui.otlp.jsonl
agentest std run --otlp build/expense_bot_ag_ui.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes: `trace` is the ordered event list the runtime
streamed (what CopilotKit receives over SSE), and `output` is what your system of record did, not what the model
claimed:

```python
import json

events = [...]  # the AG-UI events of one run, in order
line = {
    "agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
    "trace": events,
    "output": {"final_answer": final_answer, "submitted": ledger.submitted},
}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

What maps where: text-message `delta` chunks are joined into one reply; tool-call argument `delta` chunks are
joined and parsed as JSON (a scalar or unparsable value is kept as `{"value": ...}` / `{"raw": ...}`); the
`TOOL_CALL_RESULT` is paired with its call by `toolCallId`. Lifecycle (`RUN_*`), state (`STATE_*`,
`MESSAGES_SNAPSHOT`) and reasoning events are not read. Outputs such as `submitted` / `reimbursed` come from your
own system of record, listed in the mapping file's `observations`.
