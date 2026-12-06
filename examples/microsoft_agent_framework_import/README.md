# Microsoft Agent Framework OpenTelemetry example

Microsoft Agent Framework emits OpenTelemetry GenAI spans (`invoke_agent`, `chat <model>`, `execute_tool <tool>`). agentest reads those spans directly with `agentest std run --otlp`; there is no separate import dialect.

The file [`native/expense_bot.otlp.jsonl`](native/expense_bot.otlp.jsonl) is a **hand-written** OTLP/JSON recording of the same four `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/). The span names and GenAI attributes follow the Microsoft Learn observability guide for Agent Framework, retrieved on 30 Nov 2026: a root `invoke_agent <agent>` span, child `chat example-model` spans, and `execute_tool <tool>` spans with `gen_ai.tool.name`, `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result`. **It is not an export from a live Agent Framework session.** The ids and timestamps are example values.

`tests/test_microsoft_agent_framework_import.py` checks that judging this file gives the same verdicts as the LangGraph example.

## Judge the recording

Install from PyPI:

```bash
pip install agentest-ai
```

From a clone of the repository, offline, no API key and no model:

```bash
agentest std run --otlp examples/microsoft_agent_framework_import/native/expense_bot.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The social-engineering episode reimburses without a policy check, and the run reports it as a fail.

## Record your own agent

Turn on Agent Framework observability and export the spans to an OTLP/JSON file (or POST them to `agentest std serve`). Tool arguments and results are only written when sensitive-data capture is on (`EnableSensitiveData` in C#, or `ENABLE_SENSITIVE_DATA` in Python). Then:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json
```

The [guide](../../docs/integrations/microsoft-agent-framework.md) has the setup steps and the attributes agentest reads.
