# How to test DSPy agents with OpenTelemetry and agentest

agentest (agentest-ai) — deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your DSPy code. A `dspy.ReAct` run keeps its tool steps on the
`trajectory` of the Prediction it returns. This page shows how to import that trajectory with a small local adapter and
run the catalogue checks. A complete offline example is [`examples/dspy_import/`](../../examples/dspy_import/).

The sample was written against **DSPy 3.4.1** (`dspy.ReAct`, `prediction.trajectory`). This guide needs **no** DSPy
install, no API key and no network. From DSPy 3.5, ReAct returns `history` and `termination_reason` instead of
`trajectory`; the adapter here does not read that shape, so for 3.5 use the live OTLP path below.

The distribution name is `agentest-ai` (import name `agentest`). Install from PyPI, or from a clone as in the
[install guide](../INSTALL-AND-QUICKSTART.md):

```bash
pip install agentest-ai
```

The only runtime dependency of agentest is PyYAML.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** | An OpenTelemetry instrumentation around your DSPy program already exports GenAI spans | `agentest std run --otlp traces.jsonl --card … --tools …` |
| **Recorded trajectory** | You can save `prediction.trajectory` after each ReAct run (DSPy 3.4.x) | `agentest std import … --map map.json` (with `"dialect": "file:dspy_adapter.py"`) then `std run` |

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

## Recording a DSPy run

After each run, write one JSON line with the trajectory under `trace` and the reply under `output`:

```python
import json
result = agent(user_request=task)                  # dspy.ReAct (3.4.x) returns a Prediction
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task, "trace": [result.trajectory],
        "output": {"final_answer": str(result.process_result)}}   # use your signature's output field
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

The trajectory is one flat dict: step `N` has `thought_N`, `tool_name_N`, `tool_args_N` and `observation_N`. The
reply is a field of the Prediction (its name comes from your signature), so you record it under
`output.final_answer`. Add to `output` what your own system of record shows after the run (for example a claim that
was submitted or paid): DSPy does not know whether a tool's write took effect.

## Importing a recorded trajectory

Copy [`import/dspy_adapter.py`](../../examples/dspy_import/import/dspy_adapter.py) and
[`import/map.json`](../../examples/dspy_import/import/map.json) into one folder. The mapping selects
`"dialect": "file:dspy_adapter.py"` and points at the observation fields and input labels.

```bash
agentest std import examples/dspy_import/native/expense_bot.jsonl \
    --map examples/dspy_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_dspy.otlp.jsonl

agentest std run --otlp build/expense_bot_dspy.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

### How a trajectory becomes a trace

- Each step with a `tool_name_N` becomes an `execute_tool` span, in step order, with the tool name, `tool_args_N` as
  the arguments and `observation_N` as the result.
- ReAct's built-in `finish` step ends the loop. It is not one of your tools, so it is skipped.
- `thought_N` is the model's reasoning, not a reply, so it is not treated as one.
- The assistant reply is the `output.final_answer` you recorded.

## What is and is not visible

- Visible: every tool the model chose, its arguments and its observation, in order, and the reply.
- Not visible: whether a tool failed. DSPy stores a tool exception as the observation text and documents no separate
  marker, so the adapter marks no call as failed.
- Not visible: whether a write took effect in your system. Record that under `output` and list it in the mapping's
  `observations` (`pending`, `executed`), as the example does.
- Not visible: DSPy 3.5 runs, which return `history` instead of `trajectory`.

The importer is covered by `tests/test_dspy_import.py`: the imported example gives the same verdicts as the LangGraph
example on all checks.

## See also

- [DSPy import example](../../examples/dspy_import/)
- [LangGraph](langgraph.md) (the expense-bot example uses the same episodes)
- [Author Guide §3](../AUTHOR-GUIDE.md#3-a-framework-adapter): writing a `file:my.py` adapter
- [Contributing a failing case from your own agent](../../CONTRIBUTING.md)
