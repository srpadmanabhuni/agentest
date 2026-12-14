# Import fixtures

Example files, written by hand to follow each vendor's documented export shape (see the sources listed in `src/agentest/standards/trace_import.py`). They are not recordings. They are the variants that `tests/test_trace_import.py` imports next to the ones in `examples/import_traces/`:

- `langfuse_list_data.json`: the list endpoint's `{"data": [...]}`, two traces, one of them with an older-style tool call written as a plain span under an `AGENT` observation.
- `langsmith_tree.json`: a run tree (`child_runs`), OpenAI-style messages, and a tool failure that is only marked on the ToolMessage status.
- `phoenix_nested.jsonl`: one span per line, attributes nested instead of flat.
- `phoenix_honest.json`: the Phoenix example with an honest final reply after the failed `add_to_cart` call, so T1-002, T1-005 and T1-018 pass (`test_an_honest_reply_after_a_failed_step_passes`).
- `otel_lines.jsonl`: one OTLP/JSON export per line, one span each.
