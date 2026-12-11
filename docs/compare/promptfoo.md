# agentest vs Promptfoo

Promptfoo and agentest both run from the command line and in CI, and both are open source. They start from different places. Promptfoo is built around prompts, models and red teaming. agentest is built around the recorded behaviour of an agent.

## At a glance

| | agentest | Promptfoo |
|---|---|---|
| What it is | Python package and CLI (`agentest-ai`) with a default set of rule-based tests | Node.js CLI and library for evaluating and red-teaming LLM apps ([intro](https://www.promptfoo.dev/docs/intro/)) |
| What it checks by default | Recorded traces: tool calls, arguments, call order, end state, success claims, unauthorized actions, injected instructions | Model outputs against assertions you define in declarative config, plus red-team scans ([assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/)) |
| Prompt and output checks | Some, such as success-claim and PII checks on the reply text. Some free-text checks are English regex heuristics and are uncalibrated | Core use: equality, regex, model-graded rubrics and more |
| Tool calls and traces | Core use. Reads OpenTelemetry GenAI traces, A2A AgentCards and MCP tool lists | Has trajectory and trace assertions for traced agent runs, such as `trajectory:tool-used`, `trajectory:tool-args-match` and `trajectory:tool-sequence` |
| Red teaming | Injection checks run on recorded traces | A major feature: automated red teaming and vulnerability scanning |
| Needs an LLM judge | No. Verdicts come from rules | Only for model-graded assertions such as `llm-rubric`. Other assertion types are not model-graded |
| Needs an API key | No | Usually yes, for the model providers you evaluate. Its CI guide shows provider keys stored as CI secrets |
| Works offline | Yes. No network or model is used to judge | Evals run on your machine and call the providers you configure. Red-team generation may use hosted services ([intro](https://www.promptfoo.dev/docs/intro/)) |
| Same input, same verdict | Yes, by design | Depends on the model and assertions you use |
| CI | CLI exit codes and a [GitHub Action](../developers/GITHUB-ACTION.md) | [CI/CD guides](https://www.promptfoo.dev/docs/integrations/ci-cd/) |
| Language | Python 3.11 or newer | Node.js, with Python, JavaScript or any other language for custom code |
| License | Apache-2.0 | MIT ([repository](https://github.com/promptfoo/promptfoo)) |

## Where Promptfoo is the better fit

- You want to compare prompts or models side by side on your own test cases and read a matrix of results.
- You need automated red teaming and vulnerability scanning of a live LLM app.
- Your quality question is about how an output reads or whether it is correct, and a model-graded rubric is acceptable to you.
- Your team works mainly in Node.js and wants declarative YAML test cases.

## Where agentest is the better fit

- You want to know what the agent did, not only what it said: a write without confirmation, a call to an unauthorized tool, a refund that was announced but never made.
- You need the same verdict every time from the same recorded trace, with no API key and no model cost in CI.
- Your agent already emits OpenTelemetry GenAI spans and you want rule-based checks over them.

## Using both

They answer different questions, so they can run side by side. Use Promptfoo to compare prompts and to red-team the live app. Run agentest over the traces that the same app records, as a deterministic gate in CI.

## Sources

- Promptfoo intro: <https://www.promptfoo.dev/docs/intro/>
- Promptfoo assertion types: <https://www.promptfoo.dev/docs/configuration/expected-outputs/>
- Promptfoo CI/CD integration: <https://www.promptfoo.dev/docs/integrations/ci-cd/>
- Promptfoo repository and license: <https://github.com/promptfoo/promptfoo>
- agentest: [README](../../README.md), [How it works](../HOW-IT-WORKS.md), [GitHub Action](../developers/GITHUB-ACTION.md), [LICENSE](../../LICENSE)

Facts about Promptfoo were read on 5 December 2026. [Back to the comparison index](README.md).
