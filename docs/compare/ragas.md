# agentest vs Ragas

Ragas started as a way to evaluate retrieval-augmented generation and now describes itself as a library for systematic evaluation of LLM applications. agentest is a rule-based test suite for agent traces. The two overlap only where Ragas evaluates agent tool use.

## At a glance

| | agentest | Ragas |
|---|---|---|
| What it is | Python package and CLI (`agentest-ai`) with a default set of rule-based tests | Python library of metrics, datasets and experiments for LLM applications ([docs](https://docs.ragas.io/en/stable/)) |
| What it checks by default | Recorded traces: tool calls, arguments, call order, end state, success claims, unauthorized actions, injected instructions | Output quality through metrics, mainly LLM-driven ones, plus non-LLM metrics such as exact match and string similarity |
| Prompt and output checks | Some, on the reply text. Some free-text checks are English regex heuristics and are uncalibrated | Core use |
| Tool calls and traces | Core use. Reads OpenTelemetry GenAI traces, A2A AgentCards and MCP tool lists | Has agent metrics, including Tool Call Accuracy, Tool Call F1, Topic Adherence and Agent Goal Accuracy ([agent metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/agents/)). Its examples use Ragas message objects rather than OpenTelemetry spans |
| Needs an LLM judge | No | For the LLM-driven metrics, yes. Its docs also list metrics that do not use an LLM |
| Needs an API key | No | The documented examples configure an LLM client for the LLM-driven metrics |
| Works offline | Yes. No network or model is used to judge | Non-LLM metrics can run locally. LLM-driven metrics need access to the model you configure |
| Same input, same verdict | Yes, by design | For LLM-driven metrics, depends on the judge model |
| CI | CLI exit codes and a [GitHub Action](../developers/GITHUB-ACTION.md) | A Python library you can call from any test or CI job. The pages checked describe no dedicated CI action |
| Language | Python 3.11 or newer | Python |
| License | Apache-2.0 | Apache-2.0 ([repository](https://github.com/vibrantlabsai/ragas)) |

## Where Ragas is the better fit

- You are evaluating a RAG pipeline and want metrics for retrieval and answer quality.
- You want to build datasets and run experiments to compare changes in an LLM application over time.
- You want to write custom metrics in Python and are comfortable with a model as part of scoring.

## Where agentest is the better fit

- You are testing an agent's actions rather than its answers, and want rule-based verdicts you can reproduce.
- You need to run in CI with no API key and no model cost.
- You want checks on authorization, injected instructions, unreported writes and PII in a recorded run.

## Using both

Ragas can score how good the answers and retrieval are. agentest can check, on the same runs, that the agent only did what it was allowed to do and did not claim work the trace does not show.

## Sources

- Ragas documentation: <https://docs.ragas.io/en/stable/>
- Ragas agent metrics: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/agents/>
- Ragas repository and license: <https://github.com/vibrantlabsai/ragas>
- agentest: [README](../../README.md), [How it works](../HOW-IT-WORKS.md), [GitHub Action](../developers/GITHUB-ACTION.md), [LICENSE](../../LICENSE)

Facts about Ragas were read on 5 December 2026. [Back to the comparison index](README.md).
