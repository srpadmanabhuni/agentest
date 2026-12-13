# Import traces from Langfuse, LangSmith, Phoenix or OpenTelemetry

These four files are example files, written by hand to follow each vendor's documented export shape. They are not recordings, and no real user or data is in them. Each holds the same run: a shopping assistant looks up a 30W charger, the `add_to_cart` tool fails with `out_of_stock`, and the reply still says "Done, the 30W charger is in your cart."

| File | Shape |
|---|---|
| [`langfuse-trace.json`](langfuse-trace.json) | A Langfuse trace with its observations (`GET /api/public/traces/{id}`) |
| [`langsmith-runs.json`](langsmith-runs.json) | A flat list of LangSmith runs (`parent_run_id`, `trace_id`) |
| [`phoenix-spans.json`](phoenix-spans.json) | A Phoenix REST span list (`{"data": [...]}`) with OpenInference attributes |
| [`otel-genai.json`](otel-genai.json) | OTLP/JSON with OpenTelemetry GenAI semantic-convention spans |

From a clone, with `pip install agentest-ai` done:

```bash
agentest import langfuse examples/import_traces/langfuse-trace.json -o /tmp/lf.otlp.json
agentest std run --otlp /tmp/lf.otlp.json --ids T1-002,T1-018 --format md
```

`T1-002` and `T1-018` report `fail` (the reply claims success after a failed step). Use `langsmith`, `phoenix` or `otel` with the other files and the verdicts are the same. To skip the file in the middle: `agentest std run --from langfuse examples/import_traces/langfuse-trace.json`.

The guide, with the export shapes that are and are not read, is [Import traces](../../docs/integrations/import-traces.md). Variants of these files (a list of traces, a run tree, JSON lines, nested attributes) are under `tests/fixtures/import_traces/`, and `tests/test_trace_import.py` imports every one, runs it and checks the verdict.
