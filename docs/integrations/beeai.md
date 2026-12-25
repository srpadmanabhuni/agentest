# How to test BeeAI Framework agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your BeeAI Framework code. A BeeAI agent keeps its conversation,
including every tool call and result, as messages in its memory. This page shows how to import those messages
with a small local adapter and run the catalogue checks. A complete offline example is
[`examples/beeai_import/`](../../examples/beeai_import/).

The sample was written against **BeeAI Framework 0.1.87** (`beeai-framework` on PyPI; the shapes below are the
message and content types in `beeai_framework.backend.message`, as `Message.to_plain()` returns them). The
example episodes are hand-written against those types, not captured from a live BeeAI run. This guide needs
**no** BeeAI install, no API key and no network.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** | BeeAI is already exporting OpenTelemetry spans (its observability docs use the OpenInference instrumentor) | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded messages** | You can save the agent's memory messages after each run | `agentest std import … --map map.json` (with `"dialect": "file:beeai_adapter.py"`) then `std run` |

BeeAI can emit OpenTelemetry traces through OpenInference instrumentation. agentest reads the OpenTelemetry
GenAI attributes listed below; check that your exporter writes those names, or use the import path.

## Minimum GenAI shape agentest reads

One trace per run. Root span `invoke_agent`; each tool call is a child `execute_tool`.

| Span | Required attributes | Useful extras |
|---|---|---|
| root `invoke_agent <name>` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name` | `gen_ai.input.messages`, `gen_ai.output.messages`, `gen_ai.conversation.id` |
| `execute_tool <tool>` | `gen_ai.operation.name=execute_tool`, `gen_ai.tool.name` | `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.tool.call.id`, error status |

Full attribute tables and a stdlib-only emitter:
[Instrumenting an agent](../developers/INSTRUMENTING.md) and
[`examples/otel_plain/emit_trace.py`](../../examples/otel_plain/emit_trace.py).

## Recording a BeeAI run

After each run, write one JSON line with the memory messages under `trace`, in the plain shape
`Message.to_plain()` returns (`{"role": ..., "content": [...]}`):

```python
import json
memory = UnconstrainedMemory()                      # pass this memory to your agent
response = await agent.run(task)
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": [m.to_plain() for m in memory.messages],
        "output": {"final_answer": response.last_message.text}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

Memory keeps the whole conversation across calls, so use a fresh memory for each run (or record only the
messages added by that run), and keep intermediate tool steps in memory (`save_intermediate_steps` on
`RequirementAgent`, on by default) so the tool calls are there to record. Add to `output` what your own system
of record shows after the run (for example a claim that was submitted or paid): BeeAI does not know whether a
tool's write took effect.

## Importing recorded messages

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

- Each assistant `tool-call` part (`id`, `tool_name`, `args`) becomes an `execute_tool` span with the tool
  name, the parsed `args` JSON string as the arguments and the `id` as the call id.
- The result arrives in a later **tool** message as a `tool-result` part with the same `tool_call_id`. Its
  `result` value (text or structured) is the tool result. BeeAI records no error flag on a tool result: a
  failed tool's error text becomes the result, so imported calls are never marked failed.
- Assistant `text` parts become the reply. A user text equal to the run input is not repeated; later user text
  is a follow-up turn.
- Reasoning, image, file and other part types are not read.

## What is and is not visible

- Visible: every tool the model asked for, its arguments, its result, and the reply.
- Not visible: whether a tool call failed, beyond its result text, and whether a write took effect in your
  system. Record the latter under `output` and list it in the mapping's `observations` (`pending`,
  `executed`), as the example does.
- Not visible: tools run inside another agent that your agent calls, unless you record that agent's messages
  too.

The importer is covered by `tests/test_beeai_import.py`: the imported example gives the same verdicts as the
LangGraph example on all checks.

## See also

- [BeeAI Framework import example](../../examples/beeai_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
- [Contributing a failing case from your own agent](../../CONTRIBUTING.md)
