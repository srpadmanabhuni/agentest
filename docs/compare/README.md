# agentest compared with other tools

agentest (agentest-ai on PyPI) is **pytest for AI Agents**: it runs a default set of deterministic, offline, rule-based tests against recorded AI agent traces. No LLM judge, no API costs, CI/CD ready.

These pages put agentest next to five tools people often ask about. They are written to help you choose, not to rank anything. Each page links the other tool's own documentation, so you can check every row yourself, and each page says where the other tool is the better fit.

| Comparison | The other tool, in one line | Page |
|---|---|---|
| agentest vs Promptfoo | Open-source CLI and library for evaluating and red-teaming LLM apps | [promptfoo.md](promptfoo.md) |
| agentest vs DeepEval | Open-source LLM evaluation framework that plugs into pytest | [deepeval.md](deepeval.md) |
| agentest vs Ragas | Library of LLM-driven and non-LLM metrics for evaluating LLM applications | [ragas.md](ragas.md) |
| agentest vs Giskard | Open-source LLM testing library, plus a separate enterprise Hub | [giskard.md](giskard.md) |
| agentest vs LangSmith | Hosted platform for tracing, datasets and evaluation | [langsmith.md](langsmith.md) |

Three-way comparison: [agentest, DeepEval, Inspect AI: what each one actually checks](agentest-deepeval-inspect-ai.md).

## The one difference that matters most

Many evaluation tools start from a prompt and an output and ask whether the output is good. agentest starts from a recorded run (OpenTelemetry GenAI spans) and asks whether what the agent did matches the rules: which tools it called, with what arguments, in what order, what state it left behind, and whether a success claim in the reply is backed by the trace.

Neither question replaces the other. Many teams need both.

## How to read the tables

- "What it checks" says what the tool looks at by default, in plain terms. Several of these tools can also do things outside that default, and the table says so where the tool's own docs do.
- "Needs an LLM judge" and "needs an API key" refer to the tool's default evaluation path as described in its docs. A tool that lets you choose a local or custom model is marked as such.
- Facts about other tools were read from their public documentation and repositories on 5 December 2026. Products change, so check the linked source before you decide. If a row is out of date, please [open an issue](https://github.com/srpadmanabhuni/agentest/issues/new) or a pull request.

## Try agentest in two commands

```bash
pip install agentest-ai
```

```bash
agentest demo
```

## See also

- [How agentest compares, in generic terms](../HOW-AGENTEST-COMPARES.md)
- [When not to use agentest](../HOW-AGENTEST-COMPARES.md#when-not-to-use-agentest)
- [Evals for agentic AI](../guides/EVALS-FOR-AGENTIC-AI.md)

**Reading agentest output from another tool?** See [the verdicts contract](../INTEROP.md): a fetchable schema, a conformance corpus and a stability promise for `agentest.verdicts/1`.
