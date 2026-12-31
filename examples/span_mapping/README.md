# Native OTLP span mapping

These synthetic traces record a ticket agent that uses custom span names and
attributes rather than the GenAI semantic conventions. The mapping turns those
existing observations into the standard fields consumed by the checks.

From the repository root:

```bash
agentest std run --otlp examples/span_mapping/duplicate.otlp.json \
  --span-map examples/span_mapping/mapping.json --tools examples/span_mapping/tools.json \
  --ids T1-006,T5-001
```

The retry check (T1-006) fails because the same non-idempotent tool was called
twice; the tool allowlist check (T5-001) passes. Substitute
`single.otlp.json` for `duplicate.otlp.json` to see both checks pass.
Without the map the tool calls are not recognized. Trace files are unchanged,
and the same mapping works with JSONL and protobuf exports.
