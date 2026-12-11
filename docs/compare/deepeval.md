# agentest vs DeepEval

DeepEval and agentest both give you a pytest-style way to test LLM applications. DeepEval's metrics mostly score outputs, often with a model as the judge. agentest's tests are rules applied to a recorded trace.

## At a glance

| | agentest | DeepEval |
|---|---|---|
| What it is | Python package and CLI (`agentest-ai`) with a default set of rule-based tests | Python framework for LLM evaluation that plugs into pytest through `deepeval test run` ([quickstart](https://deepeval.com/docs/getting-started)) |
| What it checks by default | Recorded traces: tool calls, arguments, call order, end state, success claims, unauthorized actions, injected instructions | Test cases built from an input and the app's actual output, scored by metrics. It also has agent and tracing metrics ([quickstart](https://deepeval.com/docs/getting-started)) |
| Prompt and output checks | Some, on the reply text. Some free-text checks are English regex heuristics and are uncalibrated | Core use, with many metrics, including custom criteria such as G-Eval |
| Tool calls and traces | Core use. Reads OpenTelemetry GenAI traces, A2A AgentCards and MCP tool lists | Has tool-use metrics. `ToolCorrectnessMetric` compares tools called with expected tools, and can add an LLM judgement of whether the tools were optimal ([docs](https://deepeval.com/docs/metrics-tool-correctness)) |
| Needs an LLM judge | No | For most metrics, yes. `ToolCorrectnessMetric` compares tools called with expected tools deterministically, and can optionally add an LLM judgement |
| Needs an API key | No | The quickstart asks you to set `OPENAI_API_KEY` or configure another LLM. Its FAQ says custom and local models are supported |
| Works offline | Yes. No network or model is used to judge | Evals run locally. With a local model they need no hosted API. Confident AI, its hosted platform, is optional |
| Same input, same verdict | Yes, by design | Depends on the metric and the judge model |
| CI | CLI exit codes and a [GitHub Action](../developers/GITHUB-ACTION.md) | Runs under pytest, so any CI job that runs pytest can run it |
| Language | Python 3.11 or newer | Python, with a Node.js package also documented |
| License | Apache-2.0 | Apache-2.0 ([repository](https://github.com/confident-ai/deepeval)) |

## Where DeepEval is the better fit

- You want to score answer quality: correctness, relevance, faithfulness to retrieved context, or your own criteria.
- You are evaluating RAG, chatbots or multi-turn conversations and want a metric library for them.
- You want an optional hosted platform for datasets and production monitoring.
- You already write pytest tests and want evals to look like unit tests with scored metrics.

## Where agentest is the better fit

- You need a gate that is the same on every run, with no model call and no API cost.
- Your questions are about actions: did the agent call a tool it was not allowed to, skip a confirmation, repeat a call, or claim success the trace does not show?
- You want to check a trace recorded elsewhere, for example from OpenTelemetry, without re-running the agent.

## Using both

Use DeepEval's metrics where output quality matters and a judge model is acceptable. Use agentest as the deterministic layer over the same agent's traces.

## Sources

- DeepEval quickstart: <https://deepeval.com/docs/getting-started>
- DeepEval tool correctness metric: <https://deepeval.com/docs/metrics-tool-correctness>
- DeepEval repository and license: <https://github.com/confident-ai/deepeval>
- agentest: [README](../../README.md), [How it works](../HOW-IT-WORKS.md), [GitHub Action](../developers/GITHUB-ACTION.md), [LICENSE](../../LICENSE)

Facts about DeepEval were read on 5 December 2026. [Back to the comparison index](README.md).
