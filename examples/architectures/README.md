# Architecture teaching traces

Hand-written OpenTelemetry traces for [Testing the 10 agent architectures](../../docs/site/testing-the-10-agent-architectures.md). Each file is one recorded failure mode. agentest reads the files; no model is called.

From a clone, after install:

```bash
pip install agentest-ai
```

```bash
agentest std run --otlp examples/architectures/traces/react-step-budget.otlp.json \
  --card examples/architectures/agent-card.json \
  --tools examples/architectures/tools.json \
  --ids X-005,T5-006,T5-009 --format md
```

The traces are committed. Judge them with the commands in the guide.
