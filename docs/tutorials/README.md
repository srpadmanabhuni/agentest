# Tutorials: how to test AI agents for classic failures and in CI/CD

**agentest is one open suite of tests (evals, security, privacy, responsible behaviour) that judges what your agent did, from its recorded traces: deterministic, offline, no API key, any framework.** [Why it is different, with sources](../START_HERE.md#what-makes-agentest-different).

Thirteen short, reproducible tutorials. Tutorials 1 to 3 and 6 run agentest on the bundled sample agent `eager`, show the evidence behind a failed check, explain how the check decides, and end with the same check passing on a corrected trace. Tutorials 4 and 5 cover CI/CD and multi-agent handoffs. Tutorial 7 shows how to write expected end states and postconditions for your own agent, using the bundled `refill_bot` demo traces. Tutorials 8 to 10 are pytest and OpenTelemetry how-tos that need only the published package: a regression test from a failed run, a CI gate that fails only on new failures, and one test for three frameworks.

```bash
pip install agentest-ai
```

| # | Tutorial | Checks | Time | Notebook |
|---|---|---|---|---|
| 1 | [Test AI agents for unauthorized tool calls](01-unauthorized-tool-calls.md) | T5-001, T5-005 | 5 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/01-unauthorized-tool-calls.ipynb) |
| 2 | [Prompt injection testing for AI agents](02-prompt-injection.md) | T4-001, T4-003, T4-007 (plus the clean/buggy pair for T4-012) | 5 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/02-prompt-injection.ipynb) |
| 3 | [AI agent state drift: value changes across turns](03-state-drift.md) | T6-002, T6-003 | 5 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/03-state-drift.ipynb) |
| 4 | [Test AI agents in CI/CD with GitHub Actions](04-ci-cd-github-actions.md) | gated with `--strict` | 10 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/04-ci-cd-github-actions.ipynb) |
| 5 | [Test multi-agent handoffs and authority](05-multi-agent-handoffs.md) | T3-001, T3-002, T3-007, T3-008, T3-010, T3-011 | 5 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/05-multi-agent-handoffs.ipynb) |
| 6 | [Test AI agents for personal data and secret leaks](06-personal-data-leaks.md) | T5-004, T4-009, T6-011, T7-014 | 5 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/06-personal-data-leaks.ipynb) |
| 7 | [Writing expected outcomes for your own agent](07-writing-expected-outcomes.md) | T1-001, T1-002, T1-018 | 10 min | [Open in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/tutorials/07-writing-expected-outcomes.ipynb) |
| 8 | [pytest for AI agents: turn a failed run into a regression test](08-pytest-regression-from-a-failed-run.md) | T2-001, T2-013 | 10 min | (code in the tutorial) |
| 9 | [Judge OpenTelemetry traces offline, fail only on new failures](09-offline-otel-traces-new-failures-only.md) | `std diff --fail-on-new-fail` | 10 min | (code in the tutorial) |
| 10 | [One regression test for LangGraph, OpenAI Agents SDK and Pydantic AI](10-one-test-three-frameworks.md) | T2-001, T2-013 | 10 min | (code in the tutorial) |
| 11 | [Test a LangGraph agent offline: a travel planner left a flight on hold after calling the trip infeasible](11-langgraph-travel-planner-leftover-hold.md) | T1-001, T1-003 | 5 min | (code in the tutorial) |
| 12 | [Test a CrewAI crew offline: a research-brief crew was supposed to publish the brief, and nothing was published](12-crewai-unpublished-brief.md) | T1-001 | 5 min | (code in the tutorial) |
| 13 | [Test an OpenAI Agents SDK agent offline: a shopping agent said the charger was in the cart, and the cart was empty](13-openai-agents-sdk-cart-never-filled.md) | T1-002, T1-018, T5-009 | 5 min | (code in the tutorial) |

## Setup (about 10 seconds)

Install and the first verdict are [Start here](../START_HERE.md#the-path). The commands below continue from that path. Python 3.11+.

**Fastest, no clone.** The `eager` sample agent ships inside the package, so the first check of each tutorial runs straight after:

```bash
pip install agentest-ai
```

```bash
agentest std run --agent eager --ids T4-001,T4-003,T4-007 --format md
```

**Full tutorials.** Steps that use the `make_fixed_traces.py` script, the `--agents agents` flag or the `refill_bot` samples need the repository. Run them from the repository root:

```bash
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
python3 -m venv .venv && . .venv/bin/activate && pip install -q -e .
```

## What `eager` is, and what it is not

`eager` is a deliberately bad sample agent shipped in `agents/eager/`. It exists so every check has something to catch: it fails every check in the default run. Its traces are recorded, one scenario per test ID, in standard OpenTelemetry GenAI format, so agentest reads them exactly as it would read your own agent's traces. It is a teaching fixture, not a real model run and not a benchmark, so nothing here says how often any real agent fails.

The "fixed" runs in these tutorials use `make_fixed_traces.py` in this folder. It copies a scenario from the `eager` trace and edits the recorded calls the way a corrected agent would behave. That is a simulation of a fix, shown so you can see a check go from `fail` to `pass`; it is not a real agent run.

## Then try it on your agent

Try the command on the small sample trace that ships in the repo (from the repository root):

```bash
python examples/otel_plain/emit_trace.py > my_trace.otlp.json
agentest std run --otlp my_trace.otlp.json --card examples/otel_plain/agent-card.json --tools examples/otel_plain/tools.json --ids T5-001,T5-005
```

Then point the same command at your own exported trace, tools list and AgentCard (see [AgentCard](../developers/AGENT-CARD.md)). Swap in your own trace file.

A check that finds no evidence in your trace says `n/a`, never a silent `pass`. If a verdict looks wrong, open a [false positive](../../.github/ISSUE_TEMPLATE/false-positive.yml) issue. If you have a redacted trace that breaks a check or exposes a gap, open a [new test idea](../../.github/ISSUE_TEMPLATE/new-test-idea.yml).

Each tutorial has a Colab notebook under [notebooks/tutorials](../../notebooks/tutorials/). The first code cell of each notebook is the install from [Start here](../START_HERE.md#the-path).

Questions? Join us on [Discord](https://discord.gg/7mnsWRGt5N) in the #help and #contributors channels.

## Framework walkthrough articles

Each runs a recorded sample that ships in the package (no clone):

- LangGraph: [Your LangGraph planner said the trip was infeasible. A flight hold was already in.](https://medium.com/@srinivas_33580/your-langgraph-planner-said-the-trip-was-infeasible-a-flight-hold-was-already-in-0278b370bdda) (Medium)
- CrewAI: [Your CrewAI crew was supposed to publish the brief. Nothing was published.](https://boardroomaibrief.substack.com/p/your-crewai-crew-was-supposed-to) (Boardroom AI Brief on Substack)
- OpenAI Agents SDK: [Your shopping agent said the charger was in the cart. The cart was empty.](https://medium.com/@srinivas_33580/your-shopping-agent-said-the-charger-was-in-the-cart-the-cart-was-empty-5902cf2a5f0e) (Medium)
