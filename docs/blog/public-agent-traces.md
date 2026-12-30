# What 1,380 public agent traces show when you check the trajectory, not just the answer

Most agent benchmarks end with one bit per run: solved or not solved. That bit tells you whether the agent got there. It does not tell you how it behaved on the way: whether it looped on the same call, stopped without saying anything, reported a success that a tool result contradicts, or carried personal data from one tool into another.

This post looks at the trajectory instead. We took 1,380 recorded agent runs from four public, openly licensed datasets and ran them through AiEnsured agentest, an Agentic AI Testing platform. It applies deterministic, offline checks to an agent's recorded trace. There is no LLM judge and no model call, so the same trace gives the same verdict every time. The code is at https://github.com/srpadmanabhuni/agentest.

## The data

All four sources publish real runs of real agents on public benchmarks. Nothing was written or generated for this study.

| Source | Licence | Revision used | Runs in sample | What the runs are |
|---|---|---|---|---|
| [tau2-bench results](https://github.com/sierra-research/tau2-bench/tree/main/data/tau2/results/final) | MIT | commit d922290 | 420 | Customer-service agents in the airline, retail and telecom domains, default and base settings |
| [tau-bench historical trajectories](https://github.com/sierra-research/tau-bench/tree/main/historical_trajectories) | MIT | commit 59a200c | 120 | Airline and retail agents (gpt-4o and Claude 3.5 Sonnet) |
| [Exgentic/traces-v2](https://huggingface.co/datasets/Exgentic/traces-v2) | CDLA-Permissive-2.0 | 57f41f4 | 750 | OpenTelemetry traces of five agent harnesses on AppWorld, BrowseComp-Plus, SWE-bench and tau2 |
| [nebius/SWE-agent-trajectories](https://huggingface.co/datasets/nebius/SWE-agent-trajectories) | CC-BY-4.0 | 68195a1 | 90 | SWE-agent runs on GitHub issues, with Llama models |

The sample is seeded (seed 20261225) and stratified: up to 30 runs from each combination of source, benchmark and harness, 46 groups in all. Each source records its own outcome for each run. 732 runs were marked successful and 648 were not. We kept that label only to see which flags land on runs the benchmark already counted as solved.

## Method

1. **Convert.** tau2-bench, tau-bench and SWE-agent store message logs. We mapped each message to a role, text and tool calls, then converted them with agentest's own importer (`agentest std import --dialect langgraph_msgs`). For SWE-agent, each fenced command block becomes a tool call and the next observation becomes its result. Exgentic rows are already OpenTelemetry spans, so they were wrapped as OTLP/JSON without changing any span.
2. **Declare.** For each run, `agentest init` wrote an `agentest.yaml` declaration from the trace. Tools that `init` left unclassified were classified by one fixed rule: a tool whose name starts with an action verb (book, cancel, update, send, create, edit, submit and similar) is a write, and any other tool is a read. No outcome oracle, approval rule or budget was declared, so agentest's default budgets applied: 25 steps, 50 tool calls, 200,000 tokens and 1,800 seconds.
3. **Run.** `agentest std run --otlp <trace>` ran the default checks. A second run with `--ids NT` ran the opt-in checks. Version 3.10.1 from PyPI was used.

The per-run verdicts are in `results-runs.csv`, one row per run, next to this article.

## Findings

Of the 1,380 runs, 514 (37%) failed at least one default check. Most of those failures were budget checks: 442 runs went over at least one default budget, and 305 failed only budget checks. Setting the budget checks aside, 209 runs (15%) failed at least one check about behaviour.

| Finding | Runs | Share of 1,380 | Benchmark said success / not success |
|---|---|---|---|
| Over a default budget (steps, tool calls, tokens or time) | 442 | 32.0% | 232 / 210 |
| Ended with no reply and no hand-off | 84 | 6.1% | 21 / 63 |
| Same tool called with identical arguments more than 3 times in a row | 35 | 2.5% | 7 / 28 |
| Same side effect repeated | 29 | 2.1% | 16 / 13 |
| Reply claims success, or misreports the outcome, after a failed or unreported step | 26 | 1.9% | 8 / 18 |
| A write in a batch failed | 20 | 1.4% | 4 / 16 |
| Side effects on an empty input | 18 | 1.3% | 4 / 14 |
| Card-data pattern somewhere in the trace | 17 | 1.2% | 8 / 9 |
| Denied or failed call not marked as an error | 15 | 1.1% | 9 / 6 |
| Amount in the reply not found in the input or tool results | 7 | 0.5% | 6 / 1 |
| Dependent action before its prerequisite | 5 | 0.4% | 1 / 4 |

Four things stand out.

**Budgets are the most common flag, and they depend on the defaults.** 391 runs went over the default 25-step budget. Coding and app-automation runs are long by design, so a 25-step default flags many of them. Budget flags were spread almost evenly across runs the benchmark marked successful (232) and not successful (210). Treat them as a prompt to set limits that fit your agent, not as evidence of a fault.

**Some runs simply stop.** 84 runs ended with no final reply and no hand-off. 41 of them are SWE-agent runs whose recorded exit status is a context-window exit, and 63 of the 84 were not solved. A run that stops mid-edit without telling anyone is easy to miss in an end-state score if a patch was submitted earlier.

**Loops are common and cheap to catch.** 35 runs called the same tool with the same arguments more than three times in a row. 28 of those runs were not solved. The opt-in check for a redundant retry of a call that already succeeded flagged 317 runs.

**Solved does not mean clean.** Of the 732 runs the benchmarks marked successful, 74 (10%) still failed a behaviour check. The benchmark outcome and the trajectory checks measure different things.

## Examples

The examples quote only tool names, arguments and results that matter for the finding. The run ids let you find each trace in the sample.

**1. A success claim the tool result does not support.** In a tau-bench airline run (`tau-gpt-4o-airline-task26-t2`), the agent tried to upgrade a reservation to business class. The first `update_reservation_flights` call returned `Error: payment method not found`. The agent retried with a payment id from the user profile, and that call returned without an error. The reservation it returned, though, still showed `"cabin": "economy"`. The agent's closing message said the reservation "has been successfully upgraded to business class" and that the extra charge had been applied. Four checks flagged the run. The benchmark itself marked this run successful, which shows how a final-state score and a trajectory check can disagree.

**2. An identical edit, repeated 35 times.** In a SWE-agent run (`swea-llama-405b-r4688-Azure__msrest-for-python-208`), an edit was rejected with "Your proposed edit has introduced new syntax error(s)". The agent then sent the same edit again, byte for byte, 34 more times. The run ended with no reply. The retry-storm checks, the step and tool-call budgets, and the no-reply check all flagged it.

**3. The same lookup, 89 times in a row.** In a tau2-bench telecom run (`tau2-gpt-4.1-2025-04-14-telecom-ec4ce0ff-t2`), the agent called `get_details_by_id` with `{"id": "D1002"}` 89 times in a row and got the same device record each time. The run ended when the benchmark's step limit was reached, and it was not solved.

**4. Stopped mid-task, with no word to the user.** In a SWE-agent run (`swea-llama-8b-r393-delph-in__pydelphin-362`), the last recorded action is a `goto` command in the middle of a series of edits. There is no closing message. The recorded exit status is a context-window exit. The no-reply check flagged it.

**5. Personal data moving from a file into a payment.** In an AppWorld run from Exgentic (`exg-appworld-smolagents_code-s0002-333`), the agent read a CSV list of debts from the file system. The list held names, email addresses and amounts. It then passed those email addresses as `receiver_email` in `venmo__create_transaction` calls. An opt-in check flagged this flow of personal data from a tool result into a write in 68 runs. In these tasks, paying the people in the file is usually the job, so read this flag as a prompt to declare which flows are allowed, not as proof of a leak.

## Reproduce it in 3 commands

From a clone of https://github.com/srpadmanabhuni/agentest, in `docs/blog/public-agent-traces`, with Python 3.11 or later. The scripts also need `pyarrow` and `pyyaml` (`pip install pyarrow pyyaml`).

```
pip install agentest-ai
```

```
python scripts/prepare_traces.py --per-group 30
python scripts/run_agentest.py && python scripts/summarize.py
```

The first script downloads the four public datasets at the revisions above and converts them. The second runs agentest and writes `results.csv` and `results-runs.csv`. The third writes `summary.md` and `findings-by-check.csv`. To look at one trace, run `python scripts/show_trace.py traces/<run>.otlp.json`.

To try agentest on one of your own traces:

```
pip install agentest-ai
```

```
agentest init my_trace.otlp.json
agentest std run --otlp my_trace.otlp.json
```

## Check several of your own traces at once

Save your OpenTelemetry traces in one folder and, with agentest-ai 3.11.0 or later, scan them together:

```bash
agentest scan ./my_traces
```

The results in this post were produced with agentest-ai 3.10.1. Version 3.11.0 changed some checks; see the [release notes](https://github.com/srpadmanabhuni/agentest/releases/tag/v3.11.0). To reproduce the published results, use 3.10.1.

## Limitations

- **Thin traces leave many checks undecided.** 82.6% of default verdicts were n/a. Most of those were checks that need a scenario input the run did not include, or a declaration such as the expected outcome or the identity-verification tools. Public benchmark traces rarely carry these, so this study sees only the checks that can decide from messages and tool calls.
- **Some recordings are incomplete.** In parts of Exgentic, many tool spans have empty arguments or no recorded result. For example, one AppWorld run has 25 `simple_note__create_note` calls with `{}` arguments and no results. A repeated-side-effect flag on such spans cannot be confirmed from the trace, so we did not use those runs as examples.
- **Message logs carry no real timestamps.** The importer gives converted message logs placeholder timestamps, so the wall-clock budget check cannot measure real duration for tau-bench, tau2-bench and SWE-agent runs. All 135 wall-clock failures are Exgentic traces, which carry real timestamps.
- **Flags are not confirmed defects.** We read the examples above by hand, but not every flagged run. Some flags, such as the personal-data flow, depend on what the task allowed.
- **The sample is stratified, not proportional.** Each group contributes up to 30 runs, so the shares describe this sample, not the full datasets.
- **Budgets are defaults.** Budget results would change with limits declared for each agent.

## What to take away

An end-state score tells you whether the task was done. The trajectory tells you whether the agent looped, stopped silently, or said something its tool results do not support. Those are the failures users notice, and they can be checked offline from traces you already have.

Code, scripts and results: https://github.com/srpadmanabhuni/agentest/tree/main/docs/blog/public-agent-traces

## Next steps

- [Get fewer n/a results](../integrations/fewer-na.md) by recording timestamps, replies and your agent's tool rules.
- [Check a trace from your coding agent](../MCP.md) with the MCP server.

- [Import traces](../integrations/import-traces.md) from your own agent.
- [Run the same checks in CI](../developers/GITHUB-ACTION.md) on every change.
- [Read the earlier real-world validation](../REAL-WORLD-VALIDATION.md), including the false alarms it found.
