# Trace audit samples

Inputs for the [free trace audit](../../docs/TRACE-AUDIT.md), where a GitHub issue form runs agentest on a pasted trace.

- `sample-trace.otlp.json`: one OTLP/JSON run of a shopping agent whose reply claims success. Paste it into the form (format: OpenTelemetry OTLP/JSON), or run `agentest std run --otlp examples/trace-audit/sample-trace.otlp.json --format md`.
- `sample-native-log.jsonl`: one native-log record for the `events` dialect (form format: Native log, dialect: events). The final reply sits in `output.final`.
