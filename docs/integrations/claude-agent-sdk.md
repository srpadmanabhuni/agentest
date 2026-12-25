# How to test Claude Agent SDK agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Claude Agent SDK code. The messages of an agent run, including every tool
call and tool result, can be saved after the run and imported with a small local adapter; then the catalogue checks run
on them. A complete offline example is [`examples/claude_agent_sdk_import/`](../../examples/claude_agent_sdk_import/).

The field names in the example follow the Anthropic Messages content-block format used by the Claude Agent SDK
(assistant `tool_use` blocks with `id`, `name`, `input`; user `tool_result` blocks with `tool_use_id`, `content`,
`is_error`). The sample was written by hand, not captured from a live run. The field names were checked against
`claude-agent-sdk` 0.2.190: `TextBlock.text`, `ToolUseBlock.id/name/input` and
`ToolResultBlock.tool_use_id/content/is_error` in `claude_agent_sdk/types.py`. This guide needs **no** Claude Agent SDK install, no API key and no network.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** | Your code already exports OpenTelemetry GenAI spans for the run | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded messages** | You can save the run's messages after each run | `agentest std import … --map map.json` (with `"dialect": "file:claude_agent_sdk_adapter.py"`) then `std run` |

## Minimum GenAI shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Full attribute tables and a stdlib-only emitter:
[Instrumenting an agent](../developers/INSTRUMENTING.md) and
[`examples/otel_plain/emit_trace.py`](../../examples/otel_plain/emit_trace.py).

## Recording a run

After each run, write one JSON line with the run's messages under `trace`:

```python
import json
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": messages,
        "output": {"final_answer": final_text.strip()}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

Use one record per run, with only the messages that run added. Add to `output` what your own system of record shows
after the run (for example a claim that was submitted or paid): the SDK does not know whether a tool's write took
effect.

## Importing recorded messages

Copy [`import/claude_agent_sdk_adapter.py`](../../examples/claude_agent_sdk_import/import/claude_agent_sdk_adapter.py)
and [`import/map.json`](../../examples/claude_agent_sdk_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:claude_agent_sdk_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/claude_agent_sdk_import/native/expense_bot.jsonl \
    --map examples/claude_agent_sdk_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_claude_agent_sdk.otlp.jsonl

agentest std run --otlp build/expense_bot_claude_agent_sdk.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How messages become a trace

- Each assistant `tool_use` block (`id`, `name`, `input`) becomes an `execute_tool` span with the tool name, the input
  as the arguments and the `id` as the call id.
- The result arrives in a later **user** message as a `tool_result` block with the same `tool_use_id`. `content` is the
  result (a string, or the text of a list of text blocks), and `is_error: true` marks the call failed.
- Assistant `text` blocks become the reply. A user text equal to the run input is not repeated; later user text is a
  follow-up turn.
- Thinking, image and other block types are not read.

## What is and is not visible

- Visible: every tool the model asked for, its input, its result and whether it was flagged as an error, and the reply.
- Visible: a call to a tool that is not in the declared tool list (`--tools`). T5-001 fails on it, as the second run in
  the example shows.
- Not visible: whether a write took effect in your system. Record that under `output` and list it in the mapping's
  `observations` (`pending`, `executed`), as the example does.
- Not visible: tools run inside a subagent that your agent starts, unless you record that subagent's messages too.

The importer is covered by `tests/test_claude_agent_sdk_import.py`: the declared-tools run passes T5-001, and the
undeclared-tool run fails it.

## See also

- [Claude Agent SDK import example](../../examples/claude_agent_sdk_import/)
- [Strands Agents](strands.md) (the recorded-messages pattern this example follows)
- [LangGraph](langgraph.md) (the expense-bot example uses the same tool list)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
- [Contributing a failing case from your own agent](../../CONTRIBUTING.md)
