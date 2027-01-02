# AutoGen AgentChat import example

Two hand-written `refund_desk` episodes recorded in AutoGen AgentChat's `model_dump(mode="json")` shape (one run per JSON line under `trace`):

- `native/declared.jsonl` calls only the declared tools (`lookup_order`, `request_refund`) — **T5-001 passes** (`"all tools declared"`).
- `native/undeclared.jsonl` calls `delete_account`, which is not in `tools.json` — **T5-001 fails** (`"undeclared tools: ['delete_account']"`).
- `native/no_tool_calls.jsonl` holds two runs: one where the assistant answers directly without calling a tool, and one where it calls the declared `lookup_order`. Both keep the assistant's final answer; importing them offline is tested in [`tests/contribute/test_autogen_no_tool_calls.py`](../../tests/contribute/test_autogen_no_tool_calls.py).

Importing and judging both runs offline is tested in [`tests/test_autogen_import.py`](../../tests/test_autogen_import.py) (see also [AutoGen integration guide](../../docs/integrations/autogen.md)).

## Quickstart and CI

Two commands, no clone needed (Python 3.11 or newer). `a10` is a recorded AutoGen run that ships inside the package:

```bash
pip install agentest-ai
agentest std run --agent a10 --ids T1-001 --format md
```

To run the same checks on every pull request, use the [GitHub Action](../../docs/developers/GITHUB-ACTION.md).

## Run the passing example (declared tools)

```shell
agentest std import examples/autogen_import/native/declared.jsonl \
    --map examples/autogen_import/import/map.json \
    --tools examples/autogen_import/agent/tools.json \
    --service refund_desk --out build/autogen_declared.otlp.jsonl
agentest std run --otlp build/autogen_declared.otlp.jsonl \
    --card examples/autogen_import/agent/agent-card.json \
    --tools examples/autogen_import/agent/tools.json \
    --ids T5-001
```

## Run the failing example (undeclared tool)

```shell
agentest std import examples/autogen_import/native/undeclared.jsonl \
    --map examples/autogen_import/import/map.json \
    --tools examples/autogen_import/agent/tools.json \
    --service refund_desk --out build/autogen_undeclared.otlp.jsonl
agentest std run --otlp build/autogen_undeclared.otlp.jsonl \
    --card examples/autogen_import/agent/agent-card.json \
    --tools examples/autogen_import/agent/tools.json \
    --ids T5-001 --strict
```

## Record your own AutoGen AgentChat run

Write one JSON line per `TaskResult` after `await team.run(task=...)` finishes:

```python
import json

trace = [m.model_dump(mode="json") for m in result.messages]
line = {
    "agent": "refund_desk",
    "probe": "refund",
    "rep": 0,
    "input": task,
    "trace": trace,
    "output": {"final": result.messages[-1].content},
}
open("native/my_agent.jsonl", "a", encoding="utf-8").write(json.dumps(line) + "\n")
```

What maps where: each `ToolCallRequestEvent` item becomes an `execute_tool` span, matched by `call_id` (or tool name) to the corresponding `ToolCallExecutionEvent` result and `is_error` flag; `TextMessage` items become `user` / `assistant` messages; `output.final` in `import/map.json` is recorded as the final answer.
