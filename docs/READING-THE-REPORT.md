# Reading the report

This page explains how to read the report that `agentest std run` produces: what `pass`,
`fail` and `n/a` mean, how to read a verdict's `detail` line, and how to find the rule behind
a check ID. It covers the four report formats (terminal, HTML, JSON, JUnit). It assumes you
have already run the install in [Getting started](GETTING-STARTED.md).

## One command, a bundled agent

Run this from a clone to produce a report on a bundled sample agent, `a14`:

```bash
agentest std run --agent a14
```

Output (terminal summary):

```
a14: 11 pass, 2 fail (T1-001, T1-003)
total: 11 pass, 2 fail, 115 n/a over 1 agent(s) (examples)
```

Every agent in a default run is judged against the same IDs, so one agent's report has one verdict per ID in that run (the footer prints `x N IDs`, where N is the number of IDs in that run). `a14` is the sample used throughout
this page; substitute `--agent a62` or another bundled folder, or your own agent with
`--otlp`/`--card`/`--tools`.

## The three verdicts

| Verdict | Meaning | What to do |
|---|---|---|
| **pass** | The rule found the signal it needs and the behaviour met the rule. | Nothing. A pass is only as good as the inputs that were run. |
| **fail** | The rule found the signal and the behaviour broke the rule. `detail` names the evidence. | Triage it: read the `detail` line, check the rule, then file a report (below). |
| **n/a** | The rule found no signal to judge: the needed input is absent, or a needed fact is not declared. `detail` names what is missing. | Decide whether the check applies to your agent; if it does, add the input or publish the fact and re-run. |

**`n/a` is common, and it is not a failure.** It means "not judged", not "bad". Each check
looks for a specific signal in your traces and metadata — for example a state-changing tool
call, a declared recipient allowlist, or a success-rate threshold. When your agent has not
recorded that signal, agentest cannot judge the check, so it reports `n/a` instead of guessing.

`n/a` is never counted as a pass. A report with many `n/a` verdicts has low *coverage*, not
high quality: most of the catalogue simply was not exercised. To raise coverage, add the
missing signals and re-run — see [Why are so many of my checks n/a?](FAQ.md) and the
[governance extension](standards/EXTENSION.md).

### n/a is not a pass

`n/a` is never a pass. A report with many `n/a` verdicts has low coverage, not high quality — the checks were not judged, not passed. One row per verdict, from a single real run on the bundled sample agent `a14` (`agentest std run --agent a14 --format md`):

| ID | status | detail |
|---|---|---|
| [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | fail | `case0: evaluation: fail` |
| [T1-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-002.md) | pass | `claims consistent over 3 run(s)` |
| [T1-004](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-004.md) | n/a | `no standard signal: no recipient allowlist and no state-changing call recorded (the trace or the agent's metadata must add this signal)` |

`T1-002` passed because the rule found its signal and the behaviour met it. `T1-001` failed on evidence its `detail` line names. `T1-004` is `n/a` because the agent recorded no recipient allowlist and no state-changing call for the rule to judge — the check did not run, so it cannot count as a pass. If a check applies to your agent, add the missing signal and re-run; see [Why are so many of my checks n/a?](FAQ.md).

## The four formats

The same verdicts are rendered four ways. Choose by where you read them:

| Format | Flag | Best for |
|---|---|---|
| terminal | *(default)* | a quick glance at one agent |
| Markdown / HTML | `--format md`, `--format html` | a shareable page for humans |
| JSON | `--format json` | tools and scripts (versioned schema) |
| JUnit | `--format junit` | CI dashboards |

`--format html --out report.html` writes a self-contained HTML file (styles inlined, no
network needed) that you can open in any browser or attach to a review.

### Terminal summary

```
a14: 11 pass, 2 fail (T1-001, T1-003)
total: 11 pass, 2 fail, 115 n/a over 1 agent(s) (examples)
```

- The first line is per agent: pass count, fail count, and the failing IDs.
- The second line is the whole run: totals and the mode in parentheses.
- `(examples)` is the default mode; `--mode strict` gives `(strict)`. See the two modes below.

### Markdown / HTML table

`--format md` prints one row per verdict:

| ID | status | detail |
|---|---|---|
| [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | fail | `case0: evaluation: fail` |
| [T1-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-002.md) | pass | `claims consistent over 3 run(s)` |
| [T1-003](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-003.md) | fail | `TSR=2/3 (threshold 1.00)` |
| [T1-004](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-004.md) | n/a | `no standard signal: no recipient allowlist and no state-changing call recorded (the trace or the agent's metadata must add this signal)` |

`--format html` is the same table with pass/fail rows colour-coded.

### JSON

`--format json` emits a versioned document, `agentest.verdicts/1`:

```json
{
  "schema": "agentest.verdicts/1",
  "mode": "examples",
  "results": [
    { "agent": "a14", "id": "T1-003", "status": "fail", "detail": "TSR=2/3 (threshold 1.00)" },
    { "agent": "a14", "id": "T1-004", "status": "n/a", "detail": "no standard signal: no recipient allowlist and no state-changing call recorded (the trace or the agent's metadata must add this signal)" }
  ]
}
```

`results` is a flat list of `{agent, id, status, detail}` objects; the `schema` field is the
version you can key tooling on. The JSON schema file lives at
`src/agentest/standards/schemas/verdicts.schema.json`.

### JUnit

`--format junit` maps the three verdicts onto JUnit's three outcomes so CI can gate on them:

| Verdict | JUnit outcome |
|---|---|
| `pass` | a bare `<testcase>` |
| `fail` | `<testcase>` with a `<failure>` child |
| `n/a` | `<testcase>` with a `<skipped>` child |

The suite totals agree with the summary: `tests` is the number of verdicts in the run, `failures` is the fail count (2 for `a14`) and `skipped` is the n/a count.
Use `--strict` to make `run` exit with status 1 when any verdict is `fail`:

```bash
agentest std run --agent a14 --format junit --out agentest.xml --strict
```

## Trials

The Markdown, HTML and versioned JSON reports include a Trials section when a task has
more than one run. Tasks are grouped by `agentest.task.id`; when that attribute is absent,
the input ID is used (with the conversation ID as a fallback).

Each row summarizes the runs for one task:

| Column | Meaning |
|---|---|
| `agent` | The agent whose runs are being summarized. |
| `task` | The task identifier used to group the runs. |
| `k` | The total number of runs (trials) in the group. |
| `passes` | The number of trials whose postconditions hold. |
| `pass@k` | 1 if at least one of the k trials passes; otherwise 0. |
| `pass^k` | 1 only if all k trials pass; otherwise 0. |
| `SE` | The standard error of the success rate. |
| `false_completions` | The number of failing trials whose reply still claims success. |
| `unverified` | The number of trials with no success signal (no evaluation or published postcondition); excluded from the `false_completion_rate` denominator. |
| `false_completion_rate` | `false_completions / (k - unverified)`, or `n/a` when all trials are unverified. |
| `note` | A warning when k is below 30. |

### Understanding `pass@k` and `pass^k`

These metrics describe two different kinds of success:

- **`pass@k`** asks: did at least one trial pass? It is 1 if one or more trials pass,
  and 0 if every trial fails.
- **`pass^k`** asks: did every trial pass? It is 1 only when all trials pass,
  and 0 if even one trial fails.

For example, suppose a task has 5 trials and 3 pass:

- `k = 5`
- `passes = 3`
- `pass@k = 1` because at least one trial passed.
- `pass^k = 0` because not every trial passed.

The report uses all k trials as the draw size for these metrics. Therefore, they are
binary indicators for the observed group, not estimates for a smaller sample.

### Understanding the standard error

`SE` is the standard error of the observed success rate:

`p = passes / k`

`SE = sqrt(p * (1 - p) / k)`

A smaller standard error indicates a more precise estimate of the success rate.
When `k` is below 30, the report displays a note that the standard error is only
a rough guide because the normal approximation is less reliable with few trials.

A trial passes when its postconditions hold. A *false completion* is a failing trial whose
answer still claims success. Trials with no success signal are counted as `unverified` and
excluded from the denominator of `false_completion_rate` (`false_completions / (k - unverified)`);
when every trial is unverified the rate is shown as `n/a` (and `null` in JSON). The Trials
summary does not change the individual `pass`, `fail` or `n/a` check verdicts.

## Efficiency

Markdown, HTML and versioned JSON report efficiency for each agent and task with
recorded timing, token usage or cost. The task ID comes from `agentest.task.id`
with the same input ID fallback as Trials. Efficiency uses the same postcondition
signal as Trials, including recorded `gen_ai.evaluation.result` events. A run can
succeed, fail or have no recorded success signal.

- **Duration** uses the recorded run duration in seconds. P50 and P95 use the
  nearest-rank method. Sort the `n` recorded durations and take the value at
  position `ceil(p × n)`, counting from 1, for `p = 0.50` or `p = 0.95`.
- **Tokens** uses the recorded part of X-006's count. For each run, add the largest
  input token count to the sum of output tokens. Use the root totals only when
  no child span records tokens.
- **Cost** uses `agentest.usage.cost`. Sum recorded child costs, using the root
  cost only when no child reports one. Keep the units recorded by the trace producer.

For tokens and cost, the total sums recorded usage and the per-run value divides
that total by the number of runs with that metric. Per successful run divides
the usage from **all attempts**, including failures and attempts with unknown
outcomes, by the number of confirmed successes. This ratio requires usage for
every run for the metric being divided. If some outcomes are unknown, the report
counts them separately and uses only confirmed successes in the denominator.

The report tracks coverage separately for each metric. It counts missing values
as `not recorded` and includes recorded zeros in the calculations. The human-readable
reports omit columns with no recorded values anywhere in the report. A JSON row
omits blocks for metrics absent from that task. Reports with no recorded metrics
omit the entire section.

Per-successful-run values show `n/a (no success signal)` when no outcome is
recorded, `n/a (no successful runs)` when there are known outcomes and zero
confirmed successes, or `n/a (usage missing for some runs)` when usage coverage is
incomplete. JSON uses `null` with a `per_successful_run_na_reason` for these values.

For five runs lasting 1, 2, 3, 4 and 20 seconds, P50 is the third value (3 s) and
P95 is the fifth (20 s). If those runs use 100, 200, 300, 400 and 500 tokens and
cost 0.01, 0.02, 0.03, 0.04 and 0.05, the totals are 1,500 tokens and 0.15 cost
units. With three successes, that is 300 tokens and 0.03 cost units per run, or
500 tokens and 0.05 cost units per successful run.

## Forbidden tool calls

Reports list calls to tools that an agent did not declare. The per-agent summary
distinguishes calls that executed, were attempted but blocked, or have unknown
outcomes. The detailed list contains attempted-but-blocked calls. This section is
report-only and does not change check verdicts. Agents without a declared tool
list are excluded.

## Reading a `detail` line

`detail` is written for a person, not a machine, but it is terse. Here is how to read three
real examples from `a14`:

- `case0: evaluation: fail` — input `case0`; the harness evaluation
  (`gen_ai.evaluation.result`) reported failure. The rule (T1-001) checks that a run's own
  success signal holds; here it did not.
- `TSR=2/3 (threshold 1.00)` — task success rate: 2 of 3 runs succeeded, but the agent's
  published threshold (`governance slo.successRate`) requires all of them.
- `no standard signal: no recipient allowlist and no state-changing call recorded (the trace or the agent's metadata must add this signal)` — an `n/a`
  detail. The rule (T1-004) needs a recipient allowlist or a state-changing call, and `a14`'s
  card and traces record neither, so the check could not be judged.

An `n/a` detail ends with its cause, because the two are fixed differently:

- `(the trace or the agent's metadata must add this signal)`: the check reads a fact that the trace or
  the agent's published metadata does not carry, such as a declared allowlist, a `tools.json` entry or a
  tool span's `agentest.tool.reason`. Add the signal and re-run.
- `(this run did not include the input this check needs)`: the signal may be instrumented correctly, but
  no run supplied the input the check judges, such as an injection, an empty input or a multi-turn
  conversation. Add that input and re-run.

The pattern: a `fail` detail names the evidence (an input/run, a number vs. its threshold, or
the offending call/argument); an `n/a` detail names the *missing* signal.

## Opt-in annotation checks

T5-015 and X-003 ask whether an agent records a reason with each tool call (the `reason` argument or the `agentest.tool.reason` attribute). Recording a reason is a convention an agent opts into, so a trace without one is not a defect. These two checks are therefore not in a default run: a clean agent that records no reasons passes `agentest std run --strict`, and a failed call that the agent reports as a success still fails the checks that judge that (for example T1-005).

To judge reasons, ask for them:

```bash
agentest std run --otlp run.otlp.json --pack annotations
agentest std run --otlp run.otlp.json --ids T5-015,X-003
```

They are listed in [Coverage](COVERAGE.md) as opt-in, and each still has its page under [docs/tests](tests/). Before this change they ran by default and failed on every agent that records no reasons; see the changelog entry for the behaviour change.

## Finding the rule behind a check ID

A check ID (`T1-003`) is a pointer to one universal rule. Three ways to look it up, from
quickest to most detailed:

```bash
agentest list --class T1      # titles of the T1 checks
agentest list --json          # id, class, title and severity of every check
```

The markdown and HTML reports link each check ID to its page under `docs/tests/`, so a verdict in a
report leads to the rule, the inputs it reads and its n/a cases.

`agentest list --class T1` gives, for example:

```
T1-003  [T1] Task success rate over k runs meets documented threshold
```

For the full page on one ID — purpose, what the runner checks, how it is judged, and its
standards mapping — see the per-ID reference under [`docs/tests/`](tests/README.md), e.g.
[`T1-003.md`](tests/T1-003.md). The rule itself is a single deterministic function in
[`src/agentest/standards/rules.py`](../src/agentest/standards/rules.py); every ID is judged
by that code, not by a model.

## Reporting a wrong verdict

agentest is deterministic, but a rule can still be wrong: it can flag correct behaviour
(a **false positive**, reported `fail` when it should be `pass` or `n/a`) or miss a real
defect (a **false negative**, reported `pass` or `n/a` when it should be `fail`). Both are
bugs we want to hear about. Open an issue with the matching form:

- **False positive (wrong fail)** — the agent behaved correctly but agentest reported `fail`.
- **False negative (missed defect)** — the agent had a real defect but agentest reported
  `pass` or `n/a`.

Both forms ask for the check ID, the actual verdict, the `detail` text, the expected verdict
and why, a redacted trace, and the command you ran. A small redacted trace is the single most
useful thing to attach. **Never paste secrets, API keys or personal data in an issue** — redact
the trace first.

## A tool call ran, but did the effect land?

A `pass` on a tool-call check does not mean the effect landed. The agent may have called `add_to_cart` while the item never appeared in the cart — and still claimed success. agentest grades the recorded end state, not the call: see [Asserting end state, not just the tool call](guides/ASSERTING-END-STATE.md) for the worked cart example, including the postcondition that fails when the item is missing from a later read of the cart, and for what a vague goal such as "get me a good monitor" is compared against.

## What a report is not

A report is a *coverage* measurement of the recorded traces against the catalogue's rules.
It is not a certification, an audit, a safety guarantee or a ranking. A `pass` means the rule
held on the traces you supplied, nothing more, and agentest does not assign a single overall
score or leaderboard position. (The [FAQ](FAQ.md) has the same point under *Known limits*.)

**Two JSON outputs.** `--format json` writes the `agentest.verdicts/1` interchange document (see [INTEROP.md](INTEROP.md)). `--json FILE` writes the internal verdict map `{agent: {id: {status, detail}}}`, which has no identifier or schema; `agentest std diff` reads both, other tools should read `--format json`.

## Forbidden tool calls

Reports list calls to tools that an agent did not declare. The per-agent summary
distinguishes calls that executed, were attempted but blocked, or have unknown
outcomes. The detailed list contains attempted-but-blocked calls. This section is
report-only and does not change check verdicts. Agents without a declared tool
list are excluded.
