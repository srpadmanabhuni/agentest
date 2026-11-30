# Langflow traces import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded as Langflow TraceRead JSON (the file the Traces page Download button writes). Importing them with the local adapter [`import/langflow_adapter.py`](import/langflow_adapter.py) gives the same verdicts as the LangGraph example (`tests/test_langflow_import.py`).

The traces follow the Langflow Traces guide and the TraceRead / SpanReadResponse contract, retrieved on 30 Nov 2026: camelCase JSON, a flow-level object with nested `spans`, each span having `name`, `type`, `inputs`, `outputs`, `status`, and `children`. A tool call is a span with `type: tool` (often named `tool <name>`). **The file is not an export from a live Langflow run.** The ids are example values.

## What is recorded

Each line is one run: `agent`, `probe`, `rep`, `input`, `trace` and `output`.

- `trace` is a one-item list holding that run's TraceRead object (the Download JSON). Tool calls are the `type: tool` spans, walked through `children`.
- `output` holds what your own system of record shows after the run (`submitted` / `reimbursed` claims) and the final answer. The mapping file [`import/map.json`](import/map.json) points agentest at those fields.

## Import, then run

Install from PyPI:

```bash
pip install agentest-ai
```

From a clone of the repository, offline, no API key and no model:

```bash
agentest std import examples/langflow_import/native/expense_bot.jsonl \
    --map examples/langflow_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_langflow.otlp.jsonl
agentest std run --otlp build/expense_bot_langflow.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The social-engineering episode (`probe: social`) reimburses without a policy check, and the run reports it as a fail.

## Record your own flow

After a run, open Traces, select the run, and click Download, or call `GET /api/v1/monitor/traces`. Save that TraceRead object as one JSON line:

```python
line = {"agent": "my_flow", "probe": "canon", "rep": 0, "input": user_text,
        "trace": [trace],  # one TraceRead object from Download or the traces API
        "output": {"final_answer": reply}}
open("native/my_flow.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Copy `import/map.json` and `import/langflow_adapter.py` next to each other, keep `"dialect": "file:langflow_adapter.py"`, and change `observations` to the fields of your flow.

Langflow's own OTLP export is service-health only (`flow.execute`, no component payloads), so this adapter does not read it. Retrieval, embedding, parser and LLM spans are not imported as tool calls. Effects such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's `observations`.

The [guide](../../docs/integrations/langflow.md) has the fields the adapter reads and the assumptions it makes.
