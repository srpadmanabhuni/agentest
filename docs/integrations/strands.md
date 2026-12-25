# How to test Strands Agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your Strands Agents code. A Strands `Agent` keeps its conversation, including
every tool call and result, in `agent.messages`. This page shows how to import those messages with a small local
adapter and run the catalogue checks. A complete offline example is
[`examples/strands_import/`](../../examples/strands_import/).

The sample was written against **Strands Agents 1.68.0** (`strands-agents` on PyPI; the shapes below are the
`Message`, `ToolUse` and `ToolResult` types in `strands.types`). This guide needs **no** Strands install, no API key
and no network.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** | Strands is already exporting OpenTelemetry GenAI spans | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded messages** | You can save `agent.messages` after each run | `agentest std import … --map map.json` (with `"dialect": "file:strands_adapter.py"`) then `std run` |

Strands can emit OpenTelemetry traces. agentest reads the OpenTelemetry GenAI attributes listed below; check that your
exporter writes those names, or use the import path.

## Minimum GenAI shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Full attribute tables and a stdlib-only emitter:
[Instrumenting an agent](../developers/INSTRUMENTING.md) and
[`examples/otel_plain/emit_trace.py`](../../examples/otel_plain/emit_trace.py).

## Recording a Strands run

After each run, write one JSON line with the agent's messages under `trace`:

```python
import json
result = agent(task)                                # strands.Agent call; agent.messages is the conversation
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": agent.messages,
        "output": {"final_answer": str(result).strip()}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

`agent.messages` keeps the whole conversation across calls, so use a fresh agent for each run (or record only the
messages added by that run). Add to `output` what your own system of record shows after the run (for example a claim
that was submitted or paid): Strands does not know whether a tool's write took effect.

## Importing recorded messages

Copy [`import/strands_adapter.py`](../../examples/strands_import/import/strands_adapter.py) and
[`import/map.json`](../../examples/strands_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:strands_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/strands_import/native/expense_bot.jsonl \
    --map examples/strands_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_strands.otlp.jsonl

agentest std run --otlp build/expense_bot_strands.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How messages become a trace

- Each assistant `toolUse` block (`name`, `toolUseId`, `input`) becomes an `execute_tool` span with the tool name, the
  input as the arguments and the `toolUseId` as the call id.
- The result arrives in a later **user** message as a `toolResult` block with the same `toolUseId`. Its `text` or
  `json` content is the result (several items become a list), and `status: "error"` marks the call failed.
- Assistant `text` blocks become the reply. A user text equal to the run input is not repeated; later user text is a
  follow-up turn.
- Reasoning, image, document and other block types are not read.

## What is and is not visible

- Visible: every tool the model asked for, its input, its result and whether Strands marked it an error, and the reply.
- Not visible: whether a write took effect in your system. Record that under `output` and list it in the mapping's
  `observations` (`pending`, `executed`), as the example does.
- Not visible: tools run inside another agent that your agent calls, unless you record that agent's messages too.

The importer is covered by `tests/test_strands_import.py`: the imported example gives the same verdicts as the
LangGraph example on all checks.

## See also

- [Strands Agents import example](../../examples/strands_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
- [Contributing a failing case from your own agent](../../CONTRIBUTING.md)
