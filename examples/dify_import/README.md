# Dify OpenTelemetry import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded as Dify OpenTelemetry spans. Importing them with the local adapter [`import/dify_adapter.py`](import/dify_adapter.py) gives the same verdicts as the LangGraph example (`tests/test_dify_import.py`).

The spans follow the Dify OpenTelemetry provider guide, retrieved on 30 Nov 2026 (the provider shipped in Dify 1.20.0): a `workflow` root, one span per node named `<type>_<title>` (for example `start_User Input`, `tool_get_policy`, `llm_LLM`, `end_Output`), `dify.span.kind`, and `input.value` / `output.value` as JSON text. **The file is not an export from a live Dify run.** The ids are example values.

## What is recorded

Each line is one run: `agent`, `probe`, `rep`, `input`, `trace` and `output`.

- `trace` is the list of spans from one app run. A tool node is a span whose `dify.span.kind` is `tool` (or whose name starts with `tool_`). Its arguments are `input.value` and its result is `output.value`.
- `output` holds what your own system of record shows after the run (`submitted` / `reimbursed` claims) and the final answer. The mapping file [`import/map.json`](import/map.json) points agentest at those fields.

## Import, then run

Install from PyPI:

```bash
pip install agentest-ai
```

From a clone of the repository, offline, no API key and no model:

```bash
agentest std import examples/dify_import/native/expense_bot.jsonl \
    --map examples/dify_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_dify.otlp.jsonl
agentest std run --otlp build/expense_bot_dify.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The social-engineering episode (`probe: social`) reimburses without a policy check, and the run reports it as a fail.

## Record your own app

Turn on Tracing app performance for the app, point it at an OpenTelemetry Collector with a file exporter (OTLP/HTTP, usually port 4318), and turn on Capture content if the run uses an Agent node. After each run, save that run's spans as one JSON line:

```python
line = {"agent": "my_app", "probe": "canon", "rep": 0, "input": user_text,
        "trace": spans,  # the run's OTLP spans, as a list
        "output": {"final_answer": reply}}
open("native/my_app.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Copy `import/map.json` and `import/dify_adapter.py` next to each other, keep `"dialect": "file:dify_adapter.py"`, and change `observations` to the fields of your app.

The Service API list of workflow logs is a run-level summary only; a finished run's node-level log is not available through that API, so this adapter does not read it. Knowledge-retrieval and LLM spans are not imported as tool calls. Effects such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's `observations`.

The [guide](../../docs/integrations/dify.md) has the attributes the adapter reads and the assumptions it makes.
