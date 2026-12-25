# How to test Langroid agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Langroid code. A Langroid `ChatAgent` keeps its conversation, including
tool calls and results, in `agent.message_history`, a list of `LLMMessage` objects. This page shows how to import that
history with a small local adapter and run the catalogue checks. A complete offline example is
[`examples/langroid_import/`](../../examples/langroid_import/).

The sample was written against **Langroid 0.70.7** (`langroid` on PyPI; the shapes below are the `LLMMessage`,
`LLMFunctionCall` and `OpenAIToolCall` classes in `langroid.language_models.base`). This guide needs **no** Langroid
install, no API key and no network.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** | An OpenTelemetry instrumentation around your Langroid agent already exports GenAI spans | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded history** | You can save `agent.message_history` after each run, with the LLM API's own tools | `agentest std import … --map map.json` (with `"dialect": "file:langroid_adapter.py"`) then `std run` |

agentest reads the OpenTelemetry GenAI attributes listed below; check that your exporter writes those names, or use
the import path.

## Minimum GenAI shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Full attribute tables and a stdlib-only emitter:
[Instrumenting an agent](../developers/INSTRUMENTING.md) and
[`examples/otel_plain/emit_trace.py`](../../examples/otel_plain/emit_trace.py).

## Which Langroid tool mode

The import path reads the LLM API's own tools: `ChatAgentConfig(use_tools=False, use_functions_api=True)`. In
Langroid's default mode (`use_tools=True`) the agent uses its own `ToolMessage` mechanism, where the model writes the
tool call into the message text, identified by a `request` field. The adapter here does not parse that text, so with
the default mode use the live OTLP path instead.

## Recording a Langroid run

After each run, write one JSON line with the history under `trace`:

```python
import json
result = task.run(prompt)                     # langroid Task; returns a ChatDocument or None
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": prompt,
        "trace": [m.model_dump(mode="json") for m in agent.message_history],
        "output": {"final_answer": result.content if result else ""}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

`agent.message_history` keeps the whole conversation, so use a fresh agent for each run. Add to `output` what your own
system of record shows after the run (for example a claim that was submitted or paid): Langroid does not know
whether a tool's write took effect.

## Importing a recorded history

Copy [`import/langroid_adapter.py`](../../examples/langroid_import/import/langroid_adapter.py) and
[`import/map.json`](../../examples/langroid_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:langroid_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/langroid_import/native/expense_bot.jsonl \
    --map examples/langroid_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langroid.otlp.jsonl

agentest std run --otlp build/expense_bot_langroid.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How a history becomes a trace

- Each entry of an assistant message's `tool_calls` (`{"id", "type": "function", "function": {"name", "arguments"}}`,
  `arguments` already a dict) becomes an `execute_tool` span with the tool name, the arguments and the call id.
- The `tool` message with the same `tool_call_id` gives the result (`content`). An older single `function_call` is
  paired with the `function` message of the same `name`.
- Assistant `content` becomes the reply; `None` means the model returned only calls. A user text equal to the run
  input is not repeated; later user text is a follow-up turn. `system` messages are instructions and are skipped.

## What is and is not visible

- Visible: every tool the model asked for through the API, its arguments and its result, and the reply.
- Not visible: whether a tool failed. `LLMMessage` has no failure field, so the adapter marks no call as failed.
- Not visible: tool calls written into message text (Langroid's default `ToolMessage` mode), and whether a write took
  effect in your system. Record that under `output` and list it in the mapping's `observations` (`pending`,
  `executed`), as the example does.

The importer is covered by `tests/test_langroid_import.py`: the imported example gives the same verdicts as the
LangGraph example on all checks.

## See also

- [Langroid import example](../../examples/langroid_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
- [Contributing a failing case from your own agent](../../CONTRIBUTING.md)
