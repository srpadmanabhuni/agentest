# How to test BeeAI Framework with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your BeeAI Framework code. A BeeAI `RequirementAgent` keeps the whole run,
including every tool call and result, in its memory (`response.state.memory.messages`). This page shows how to import
those messages with a small local adapter and run the catalogue checks. A complete offline example is
[`examples/beeai_import/`](../../examples/beeai_import/).

The sample was written against **BeeAI Framework 0.1.87** (`beeai-framework` on PyPI; the shapes below are the
`Message` types in `beeai_framework.backend.message` and the `RequirementAgent` runner). This guide needs **no** BeeAI
install, no API key and no network.

```bash
pip install agentest-ai
```

## Where the run data comes from

After `response = await agent.run(task)`, `response.state.memory.messages` holds the run. Each message's
`to_plain()` gives `{"role": ..., "content": [...]}`:

| Message | `role` | Content item the adapter reads |
|---|---|---|
| the task | `user` | `{"type": "text", "text": ...}` |
| a tool call | `assistant` | `{"type": "tool-call", "id", "tool_name", "args"}` (`args` is a JSON string) |
| its result | `tool` | `{"type": "tool-result", "result", "tool_name", "tool_call_id"}` |
| the answer | `assistant` | a `tool-call` to `final_answer` with `{"response": ...}` |

When a tool fails, the `RequirementAgent` writes its tool-error prompt as the result; that text opens with
`The tool has failed;`.

## Recording a BeeAI run

After each run, write one JSON line with the memory under `trace`:

```python
import json
response = await agent.run(task)
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": [m.to_plain() for m in response.state.memory.messages],
        "output": {"final_answer": response.last_message.text}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Use a fresh agent (or a fresh memory) for each run. Add to `output` what your own system of record shows after the run
(for example a claim that was submitted or paid): the memory shows that a tool was called, not whether its write took
effect.

## Importing and checking

Copy [`import/beeai_adapter.py`](../../examples/beeai_import/import/beeai_adapter.py) and
[`import/map.json`](../../examples/beeai_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:beeai_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/beeai_import/native/expense_bot.jsonl \
    --map examples/beeai_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_beeai.otlp.jsonl

agentest std run --otlp build/expense_bot_beeai.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How messages become a trace

- Each assistant `tool-call` (other than `final_answer`) becomes an `execute_tool` span with the tool name, the decoded
  `args` as the arguments (a scalar or a list is kept under `value`) and the `id` as the call id.
- The matching `tool-result` (same `tool_call_id`) is the result. A result that opens with `The tool has failed;`
  marks the call failed.
- The `final_answer` call's `response` is the reply, and its echoed result is skipped. Assistant `text` items are
  replies too. A user text equal to the run input is not repeated; later user text is a follow-up turn.
- Reasoning and other content types are not read.

## What is and is not visible

- Visible: every tool the agent ran, its input, its result, whether it failed, and the answer.
- Not visible: whether a write took effect in your system. Record that under `output` and list it in the mapping's
  `observations` (`pending`, `executed`), as the example does.
- Not visible: a tool error that a custom `tool_error` template rewords so it no longer opens with
  `The tool has failed;`.

The importer is covered by `tests/test_beeai_import.py`: the imported example gives the same verdicts as the LangGraph
example on all checks.

## See also

- [BeeAI Framework import example](../../examples/beeai_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
