# agentest vs Giskard

Giskard offers an open-source Python library for testing LLM agents and a separate enterprise platform, the Giskard Hub. This page compares agentest with the open-source library, and notes the Hub where it differs.

## At a glance

| | agentest | Giskard open source |
|---|---|---|
| What it is | Python package and CLI (`agentest-ai`) with a default set of rule-based tests | Python library for LLM testing and evaluation ([docs](https://docs.giskard.ai/)) |
| What it checks by default | Recorded traces: tool calls, arguments, call order, end state, success claims, unauthorized actions, injected instructions | Behavioural tests written as scenarios (a message to send to your agent) and checks (a rule the reply must satisfy), run under pytest ([open-source docs](https://docs.giskard.ai/oss/)) |
| Prompt and output checks | Some, on the reply text. Some free-text checks are English regex heuristics and are uncalibrated | Core use |
| Tool calls and traces | Core use. Reads OpenTelemetry GenAI traces, A2A AgentCards and MCP tool lists | Its docs include a "Testing Agents" use case and a "Spy on Internal Calls" guide. See [the open-source docs](https://docs.giskard.ai/oss/) for current scope |
| Security scanning | Injection checks over recorded traces | `vulnerability_scan` generates hostile inputs and reports the ones your agent answered when it should have refused (needs the `scan` extra) |
| Needs an LLM judge | No | Some checks are graded by an LLM judge. Others are rule checks |
| Needs an API key | No | The docs show setting an LLM provider key for the LLM-graded checks |
| Works offline | Yes. No network or model is used to judge | The scenario and check runner is local. LLM-graded checks and scans need the model you configure |
| Same input, same verdict | Yes, by design | For LLM-graded checks, depends on the judge model |
| CI | CLI exit codes and a [GitHub Action](../developers/GITHUB-ACTION.md) | The docs list a CI/CD integration guide and pytest support |
| Language | Python 3.11 or newer | Python |
| License | Apache-2.0 | Apache-2.0 ([repository](https://github.com/Giskard-AI/giskard-oss)). The Giskard Hub is a separate enterprise product |

## Where Giskard is the better fit

- You want to probe a live LLM app with generated hostile inputs and see what it answered.
- You want scenario-based behavioural tests of replies, including multi-turn and simulated users.
- You want a team platform with annotation, access control, scheduled evaluations and alerting. That is the Giskard Hub, which its docs describe as an enterprise platform.

## Where agentest is the better fit

- You want deterministic checks over a recorded run, with no model calls and no API key.
- You want to verify tool calls, call order, end state and unearned success claims from OpenTelemetry traces.
- You need CI results that are identical on every run.

## Using both

Use Giskard to generate attacks and run scenarios against the live agent. Record the traces and run agentest over them to check what the agent actually did.

## Sources

- Giskard documentation: <https://docs.giskard.ai/>
- Giskard open-source docs: <https://docs.giskard.ai/oss/>
- Giskard open-source repository and license: <https://github.com/Giskard-AI/giskard-oss>
- agentest: [README](../../README.md), [How it works](../HOW-IT-WORKS.md), [GitHub Action](../developers/GITHUB-ACTION.md), [LICENSE](../../LICENSE)

Facts about Giskard were read on 5 December 2026. [Back to the comparison index](README.md).
