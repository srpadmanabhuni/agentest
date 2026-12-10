# agentest vs LangSmith

LangSmith is a hosted platform from LangChain for tracing, datasets and evaluation. agentest is a local, open-source test suite. They are different kinds of product, so this page compares what each does and how you run it.

## At a glance

| | agentest | LangSmith |
|---|---|---|
| What it is | Python package and CLI (`agentest-ai`) with a default set of rule-based tests | Platform for observability, evaluation, prompt engineering and deployment. Cloud, hybrid and self-hosted options are documented ([evaluation docs](https://docs.langchain.com/langsmith/evaluation)) |
| What it checks by default | Recorded traces: tool calls, arguments, call order, end state, success claims, unauthorized actions, injected instructions | Whatever evaluators you define over datasets (offline) or live traffic (online) |
| Evaluator types | Fixed rule-based tests with public IDs | Human review, code rules, LLM-as-judge and pairwise comparison |
| Tool calls and traces | Core use. Reads OpenTelemetry GenAI traces, A2A AgentCards and MCP tool lists | Collects runs (traces with inputs, outputs and intermediate steps). Checks on them are evaluators you write or configure |
| Needs an LLM judge | No | Optional. LLM-as-judge is one evaluator type |
| Needs an API key or account | No | Yes for the hosted service: an account and an API key ([evaluation docs](https://docs.langchain.com/langsmith/evaluation)) |
| Works offline | Yes. No network or model is used to judge | The hosted service needs a network. A self-hosted option is documented |
| Production monitoring | No. It judges recorded traces after the fact | Yes. Online evaluation runs on live traffic, with sampling and alerting |
| Same input, same verdict | Yes, by design | Depends on the evaluators you choose |
| CI | CLI exit codes and a [GitHub Action](../developers/GITHUB-ACTION.md) | Experiments run from the SDK, so they can be scripted in CI. See the LangSmith docs for current guidance |
| Language | Python 3.11 or newer | Python and JavaScript SDKs |
| License | Apache-2.0 | The Python SDK is MIT ([repository](https://github.com/langchain-ai/langsmith-python)). The platform is a commercial service |

## Where LangSmith is the better fit

- You want one place to see traces, build datasets from real runs and compare experiments across versions.
- You need online evaluation and alerting on production traffic.
- Your team wants human review, annotation and shared workspaces.
- You are already building on LangChain or LangGraph and want first-party tooling.

## Where agentest is the better fit

- You need checks that run locally and in CI with no account, no API key and no model cost.
- You want a fixed, public list of rule-based tests with the same verdict on every run.
- You want to check traces from any framework that emits OpenTelemetry GenAI spans, without sending them to a hosted service.

## Using both

LangSmith can hold your traces, datasets and online monitors. If your traces can be exported in OpenTelemetry form, agentest can run over them as a deterministic gate before a release.

## Sources

- LangSmith evaluation docs: <https://docs.langchain.com/langsmith/evaluation>
- LangSmith Python SDK repository and license: <https://github.com/langchain-ai/langsmith-python>
- agentest: [README](../../README.md), [How it works](../HOW-IT-WORKS.md), [GitHub Action](../developers/GITHUB-ACTION.md), [LICENSE](../../LICENSE)

Facts about LangSmith were read on 5 December 2026. [Back to the comparison index](README.md).
