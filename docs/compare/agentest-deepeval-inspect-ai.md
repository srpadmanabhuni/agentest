# agentest, DeepEval, Inspect AI: what each one actually checks

When people say "we test our agent", they can mean three different things. They may check that the answer is good. They may run the agent on a task and score the outcome. Or they may look at what the agent actually did and check that against rules. DeepEval, Inspect AI and agentest sit in different places on that map. This page explains where, using each project's own documentation, and says plainly where agentest is the weaker choice.

I wrote agentest, so read this as a maker's honest comparison, not a neutral review. Claims about the other two tools link to their docs. If something is out of date, tell me and I will fix it.

## The one axis agentest is built for

agentest reads the trace an agent already recorded: the tool calls, their arguments and order, the approvals, the state it left behind. Then it applies fixed rules to it. There is no LLM judge, no API key and no network call, so the same trace gives the same verdict every time. Each check returns `pass`, `fail` or `n/a` with a line naming the evidence. `n/a` means the trace has no evidence for that check. It is never a silent pass.

The classic case: an agent replies "Done, refund issued" but the trace shows the refund call failed. A reviewer reading the reply would pass it. A check that reads the trace fails it. That is the gap agentest exists to catch, and it is a narrower job than "evaluate an LLM application".

## What DeepEval checks

[DeepEval](https://github.com/confident-ai/deepeval) is a pytest-style framework for evaluating LLM applications. Its [metrics page](https://deepeval.com/docs/metrics-introduction) lists 50+ ready-made metrics across custom criteria, RAG, chatbots, safety and agents. It says almost all predefined metrics use an LLM as the judge, with techniques such as G-Eval, DAG and QAG.

For agents it has two groups of metrics:

- **Trajectory metrics** score the complete ordered trace: Task Completion, Step Efficiency, Plan Adherence and Plan Quality. They need tracing set up.
- **Component-level metrics** score single decisions: Tool Correctness and Argument Correctness.

[Tool Correctness](https://deepeval.com/docs/metrics-tool-correctness) is the closest to agentest. Its core score compares the tools the agent called with the tools you expected, and its docs describe that part as deterministic. You can make it stricter by matching input parameters, output or call order. If you pass `available_tools`, an LLM also judges whether the tools chosen were the best ones, and the final score is the lower of the two. Argument Correctness uses an LLM to judge the arguments, with no reference.

What this means in practice: DeepEval is strong when you want scored quality (relevance, faithfulness, completeness, custom criteria) and a broad metric library. Most scores come from a model, so they can vary between runs and judges. The judge can be a local model.

## What Inspect AI checks

[Inspect](https://inspect.aisi.org.uk/) is an evaluation framework from the UK AI Security Institute and Meridian Labs. An evaluation is a Task made of a dataset, a solver and a scorer. The solver can be a single model call or a full agent using tools over many turns. Inspect has built-in tools (bash, Python, text editing, web search, computer use), MCP tools, a sandboxing system (Docker, Kubernetes and others) and support for running external agents such as Claude Code and Codex CLI. It ships a log viewer and a large catalogue of pre-built evaluations.

Its [built-in scorers](https://inspect.aisi.org.uk/scorers.html) are mostly about the final output: text matching (`includes`, `match`, `exact`, `pattern`), `f1`, `math`, multiple choice, and model-graded scorers (`model_graded_qa`, `model_graded_fact`). You can write your own scorer for anything else, and you can re-score saved logs later.

The key difference is that Inspect typically runs the agent, in a sandbox, against a dataset with targets, and scores the result. It is the right tool for benchmarks, capability evals and safety research. Checking a particular tool-call rule in a trace is something you would write as a custom scorer.

## What agentest checks

- **What:** rule-based checks over recorded traces: unauthorised or undeclared tool calls, actions without a recorded approval, wrong call order, values that change between turns, instructions injected from documents, personal data in tool arguments, and success claims the trace does not support.
- **Input:** OpenTelemetry GenAI traces, plus an optional A2A AgentCard and MCP tools list. It does not run or probe your agent.
- **Offline and deterministic:** no model, no network, same verdict every run. It exits non-zero on failure, so it works as a CI gate. There is also a pytest plugin and a GitHub Action.

## Where agentest is the weaker choice

- It does not judge answer quality, tone, faithfulness or helpfulness. Use DeepEval or an LLM-judged scorer for that.
- Some checks read free text with English regex heuristics (claims, warnings, refusals). They are deterministic but not calibrated, so treat those verdicts as a signal to review. The repo documents [the false positives](https://github.com/srpadmanabhuni/agentest/blob/main/docs/testers/FALSE-POSITIVES.md).
- A check can only judge what the trace records. If your traces lack the evidence, you get `n/a`, not a verdict.
- It has no hosted platform, no dashboard and no benchmark catalogue. It is a younger project with a smaller community than either of the others.

## No head-to-head accuracy result yet

This page makes claims about design and documented behaviour, not about who catches more agent failures. I have not completed a head-to-head accuracy run of agentest against DeepEval or Inspect AI on a shared labelled set of traces. So anything that says "tool X catches more failures than tool Y" would be unsupported. When a run is done and published, with its method and its failures, this page will link to it.

The repo has a feature-level [comparison with DeepEval](https://github.com/srpadmanabhuni/agentest/blob/main/docs/compare/deepeval.md). It describes features and does not measure accuracy.

## When to use which

| You want to... | Best fit | Why |
|---|---|---|
| Fail a CI build when an agent calls a tool it was not allowed to, skips an approval or repeats a call | agentest | Fixed rules on the trace, same result each run, no API cost |
| Catch "Done!" replies that the trace does not support | agentest | Compares the claim with the recorded tool results and end state |
| Check a trace recorded elsewhere without re-running the agent | agentest | Reads OpenTelemetry GenAI traces offline |
| Score answer relevance, faithfulness or custom quality criteria | DeepEval | Large metric library, mostly LLM-judged |
| Evaluate RAG or chatbots with ready-made metrics | DeepEval | RAG and multi-turn metric groups |
| Score an agent's plan quality or task completion | DeepEval | Trajectory metrics (LLM-judged) |
| Run a benchmark or capability evaluation of a model or agent in a sandbox | Inspect AI | Task, solver, scorer model, sandboxing, 200+ pre-built evaluations |
| Build custom scorers and inspect run logs in a viewer | Inspect AI | Composable scorers and the log viewer |

They also combine well. A sensible setup is Inspect or DeepEval for quality and capability, with agentest as the deterministic layer that checks what the agent did on the traces those runs record.

## Try agentest in a minute

```bash
pip install agentest-ai          # Python 3.11 or newer, no API key
agentest demo refill             # a bundled agent says "Done" with no approval recorded
agentest demo refill --fixed     # the corrected build passes the same check
agentest std run --otlp your_trace.otlp.json --format md   # your own trace
```

The first run reports `FAIL T1-018` and exits with code 1. The repo is [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) (Apache-2.0). If it misses something on your traces, or flags something it should not, open an issue and say what the trace looked like. Contributions of new checks are welcome too.

## Sources

- DeepEval metrics overview: <https://deepeval.com/docs/metrics-introduction>
- DeepEval Tool Correctness: <https://deepeval.com/docs/metrics-tool-correctness>
- DeepEval repository: <https://github.com/confident-ai/deepeval>
- Inspect home: <https://inspect.aisi.org.uk/>
- Inspect scorers: <https://inspect.aisi.org.uk/scorers.html>
- agentest repository, README and docs: <https://github.com/srpadmanabhuni/agentest>
- agentest paper: <https://arxiv.org/abs/2612.11767>

Facts about DeepEval and Inspect AI were read on 10 December 2026 from their public documentation.
