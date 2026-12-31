# Google Genkit import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded in the
shape of Google Genkit trace spans (the values of the `spans` map of a Genkit `TraceData`, one run per JSON line under
`trace`). Importing them with the local `genkit_adapter.py` gives the same verdicts as the LangGraph example
(`tests/test_genkit_import.py`). The sample was written against **Genkit 1.45.0** (`genkit` on npm) and needs no
Genkit install, no API key and no network.

[Two more offline runs](native/no_tool_calls.jsonl) contrast a direct answer about a receipt total with a read-only `get_policy` call for a travel limit.

## Quickstart and CI

Two commands, no clone needed (Python 3.11 or newer). `a14` is a recorded run that ships inside the package:

```bash
pip install agentest-ai
agentest std run --agent a14
```

To run the same checks on every pull request, use the [GitHub Action](../../docs/developers/GITHUB-ACTION.md).

```shell
agentest std import examples/genkit_import/native/expense_bot.jsonl \
    --map examples/genkit_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_genkit.otlp.jsonl
agentest std run --otlp build/expense_bot_genkit.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, run it under the Genkit developer tools and copy each trace from `.genkit/traces/`:

```python
import json, pathlib
data = json.loads(pathlib.Path(".genkit/traces", trace_id).read_text())
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": list(data["spans"].values()), "output": {"final_answer": reply}}
open("native/my_agent.jsonl", "a").write(json.dumps(line) + "\n")
```

What maps where: a span with `genkit:metadata:subtype` `tool.v2` (or `tool`) becomes an `execute_tool` span with the
decoded `genkit:input` as its arguments and `output` of the multipart tool response as its result;
`genkit:state: "error"` marks the call failed. The root flow's `genkit:output` is the reply. Model and `generate`
spans are not read. Outputs such as `submitted` / `reimbursed` come from your own system of record, listed in the
mapping file's `observations`. See the [guide](../../docs/integrations/genkit.md).
