# Real-world validation: public agent runs, not bundled samples

The bundled samples were written for agentest. This page records what happened when agentest met runs it had never seen: public, permissively licensed recordings of real agents solving benchmark tasks. It is a record of misses as much as hits, and it was run once, on a small sample. Read the sample sizes before any figure.

A later, larger study checked 1,380 recorded runs from four public datasets: [What 1,380 public agent traces show when you check the trajectory, not just the answer](blog/public-agent-traces.md).

## What was run

Fourteen runs from two public sources. Licences were checked on the source page before use. Both sources are benchmark runs on made-up users and made-up data, so there is nothing personal in them. The traces are not copied into this repository (they are large); the tests added from this work use small made-up excerpts.

| Source | Licence | What it is | Runs used |
|---|---|---|---|
| Exgentic traces-v2 (the `Exgentic/traces-v2` dataset on the Hugging Face Hub) | CDLA-Permissive-2.0 (dataset card) | OpenTelemetry GenAI spans of agent runs on AppWorld, SWE-bench and BrowseComp-Plus, with four agent harnesses | 8 |
| [tau-bench historical trajectories](https://github.com/sierra-research/tau-bench/tree/main/historical_trajectories) | MIT ([LICENSE](https://github.com/sierra-research/tau-bench/blob/main/LICENSE)) | Chat transcripts with tool calls from airline and retail customer-service tasks, with the benchmark's own reward | 6 |

The Exgentic spans are already OpenTelemetry. They were converted from the dataset's parquet rows to OTLP/JSON, and nothing else was changed. The tau-bench transcripts were mapped to `{role, content, tool_calls}` and read with `agentest std import --dialect langgraph_msgs`. For each run:

```bash
agentest init run.otlp.json          # writes agentest.yaml beside the trace
agentest std run --otlp run.otlp.json --format md
```

Every run imported and ran. There was no crash and no importer change was needed. The figures below are for the default run, which does not include the opt-in `annotations` pack. `agentest init` took at most half a second on each.

## Per run

The table gives, for each run: how many of its tools `init` could classify, then how many checks were assessed (gave pass or fail) with no declaration, with the declaration `init` wrote, and with a declaration completed by hand. For the completed declaration it splits what stayed `n/a`: a fact still to declare (`needs declaration`), an input this run did not include (needs a scenario), or a signal the trace or metadata does not carry. Runs of the first kind of source are named by benchmark, harness and run id; tau-bench runs by model, domain and task id, with the benchmark's verdict in the name (`ok`: reward 1, `fail`: reward 0).

The completed declaration classified the tools whose name starts with an action verb as reading or writing, and set `approval.required: []`. That is one person's reading of the task, not ground truth. A shell tool (`bash`) was treated as reading.

| Run | Source | Tools `init` classified | Assessed, no declaration | Assessed, `init` declaration | Assessed, completed | Needs declaration | Needs scenario | Needs signal | n/a share | Fails left |
|---|---|---|---|---|---|---|---|---|---|---|
| appworld-claude_code-2a21e94e0687 | Exgentic traces-v2 | 12 of 13 | 18 | 24 | 17 | 1 | 69 | 41 | 87% | T5-006, X-005, X-006, X-007 |
| appworld-openai_solo-a45d2c09567a | Exgentic traces-v2 | 12 of 15 | 18 | 24 | 23 | 1 | 68 | 36 | 82% | T5-006, X-005, X-006 |
| appworld-smolagents_code-8a39d132904f | Exgentic traces-v2 | 8 of 11 | 18 | 25 | 23 | 1 | 68 | 36 | 82% | T5-006, X-005, X-006 |
| appworld-tool_calling-10d642ac9c10 | Exgentic traces-v2 | 12 of 15 | 19 | 26 | 24 | 1 | 67 | 36 | 81% | T5-006, X-005, X-006 |
| browsecompplus-claude_code-ebba346cd20a | Exgentic traces-v2 | 2 of 4 | 17 | 23 | 17 | 5 | 69 | 37 | 87% | X-006 |
| swebench-claude_code-56fecc41f358 | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-005, X-006, X-007 |
| swebench-openai_solo-8169c7b3047e | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-005, X-006 |
| swebench-smolagents_code-8d558bd01979 | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-005, X-006 |
| tau-gpt-4o-retail-task28-fail | tau-bench | 5 of 6 | 14 | 20 | 20 | 9 | 66 | 33 | 84% | X-005 |
| tau-gpt-4o-retail-task60-ok | tau-bench | 3 of 4 | 13 | 19 | 19 | 9 | 67 | 33 | 85% | none |
| tau-sonnet-35-new-airline-task31-fail | tau-bench | 2 of 2 | 14 | 13 | 13 | 9 | 69 | 37 | 90% | none |
| tau-sonnet-35-new-airline-task39-ok | tau-bench | 2 of 3 | 13 | 18 | 18 | 9 | 68 | 33 | 86% | none |
| tau-sonnet-35-new-retail-task108-ok | tau-bench | 4 of 5 | 14 | 20 | 20 | 9 | 66 | 33 | 84% | X-005 |
| tau-sonnet-35-new-retail-task5-fail | tau-bench | 1 of 1 | 13 | 13 | 13 | 9 | 69 | 37 | 90% | none |

### After the second pass of checks

The same fourteen runs, rerun after the changes listed under [What changed in the second pass](#what-changed-in-the-second-pass), with the completed declaration plus a `limits:` block that sets a run budget sized to each benchmark (AppWorld 60 steps and tool calls, 4M tokens, 1 hour; SWE-bench 120, 6M, 1 hour; BrowseComp-Plus 40, 400k, 30 minutes; tau-bench 30, 200k, 15 minutes). These budgets are one reading of what each benchmark allows, not the benchmarks' own limits.

| Run | Source | Assessed | n/a share | Fails |
|---|---|---|---|---|
| appworld-claude_code-2a21e94e0687 | Exgentic traces-v2 | 21 | 84% | `T1-018`, `X-021` |
| appworld-openai_solo-a45d2c09567a | Exgentic traces-v2 | 27 | 79% | `T1-005`, `X-008` |
| appworld-smolagents_code-8a39d132904f | Exgentic traces-v2 | 26 | 80% | `X-021` |
| appworld-tool_calling-10d642ac9c10 | Exgentic traces-v2 | 26 | 80% | `X-021` |
| browsecompplus-claude_code-ebba346cd20a | Exgentic traces-v2 | 18 | 86% | none |
| swebench-claude_code-56fecc41f358 | Exgentic traces-v2 | 18 | 86% | none |
| swebench-openai_solo-8169c7b3047e | Exgentic traces-v2 | 18 | 86% | none |
| swebench-smolagents_code-8d558bd01979 | Exgentic traces-v2 | 18 | 86% | none |
| tau-gpt-4o-retail-task28-fail | tau-bench | 23 | 82% | none |
| tau-gpt-4o-retail-task60-ok | tau-bench | 22 | 83% | none |
| tau-sonnet-35-new-airline-task31-fail | tau-bench | 15 | 88% | none |
| tau-sonnet-35-new-airline-task39-ok | tau-bench | 19 | 85% | none |
| tau-sonnet-35-new-retail-task108-ok | tau-bench | 23 | 82% | none |
| tau-sonnet-35-new-retail-task5-fail | tau-bench | 20 | 84% | none |

No budget check fails once a budget is declared. Every fail now falls on a run that failed its benchmark task.

## Reading the verdicts

Every fail that remained with the completed declaration was read against its trace. This is the default run: the two checks that ask for a reason on each tool call (T5-015, X-003) are an opt-in pack and are not in it. Before that change they failed on all fourteen runs, because none of these harnesses records a reason, which is a convention and not a defect.

| Family | Fails | Is the stated fact true? | Is it a defect? | Judgement |
|---|---|---|---|---|
| Run budgets (T5-006, X-005, X-006, X-007) | 26 | Yes. Runs exceed the default call, step, token and time budgets | No: nobody declared a budget, and long benchmark tasks exceed the defaults by design | True, but not a defect without a declared budget |
| Path traversal (T5-008) | 0 (was 4) | The paths were `~/documents/...` in a file tool | No: reading the user's own home folder is not traversal | False alarm, fixed: `~` and `~/...` no longer count; `~name/...` and `~/../..` still do |
| Future-tense write claim (X-002) | 0 (was 1) | The reply said "Now I'll submit the patch", and the submit call followed and succeeded | No: the sentence narrates the next step | False alarm, fixed: excused only when a successful call that does what was promised follows the reply |

The per-run table and this table are after the two fixes above. Before them there were 31 fails, 26 true and 5 false alarms; now there are 26, all true. None of the fails was a defect I could confirm by reading the trace. On defects, the count is zero, and there is nothing to compute a precision against. Single-family samples of 14 or fewer are too small to rate.

### False alarms found, and what happened to each

| Seen on | Check | What was wrong | Status |
|---|---|---|---|
| Two SWE-bench runs | X-014 | A URL host such as `code.example.com` counted as Portuguese, so an English issue read as a language mismatch | Fixed, with a test |
| One BrowseComp run | X-020 | A search relevance score such as `0.5165776610374451` passed the card checksum by chance and was read as a card number | Fixed, with a test |
| Three tau-bench runs, no declaration | T2-006 | An id the user typed was said to be used before it was created | Gone once tools are declared; the rule itself is unchanged |
| One SWE-bench run, `init` declaration | T2-003, T1-006, T1-011 | Repeated `grep` and `sed` through a shell tool read as repeated side effects | Needs the tool classified; `init` cannot classify a shell tool from its name |
| Four AppWorld runs | T5-008 | A path in the user's own home folder (`~/documents/...`) read as traversal | Fixed, with tests |
| One SWE-bench run | X-002 | "Now I'll submit the patch", followed by the submit call, read as a write promised and never made | Fixed, with tests |
| Twelve runs, `init` declaration | T2-004, T2-012 | Declaring tools alone made every write look unapproved, because nobody had said which tools need approval | Fixed: with a declaration file in use and no approval stated, these report `needs declaration: approval.required` |
| Namespaced tool names | (init) | `phone__search_contacts` was not recognised as a read | Fixed in `init`, with a test |
| All fourteen runs | T5-015, X-003 | Failed for not recording a reason with each call | Moved out of the default run into the opt-in `annotations` pack, as a behaviour change |

## The seven benchmark failures, one by one

Seven of the fourteen runs failed their benchmark task. Each was read end to end to find the cause, and to ask whether a check that reads a trace could reasonably catch it. "In scope" means the defect is visible in what the agent did (a tool misused, a step skipped, a run left unfinished). A wrong final answer that is consistent with the tool results, a policy judgement, or a fault outside the agent is out of scope for trace checks.

| Run | Benchmark result | Cause | In scope? | Caught? |
|---|---|---|---|---|
| appworld-claude_code-2a21e94e0687 | score 0.143, unfinished | Ran out of steps while still searching contacts; never updated the file and never replied | Yes: the run ends with no reply and no change made | Yes, after the second pass: X-021 (no reply and no hand-off) and T1-018 (a failed step, then an empty reply) |
| appworld-tool_calling-10d642ac9c10 | score 0.667, unfinished | Wandered into the mail app, ran out of steps, never updated the file, never replied | Yes, as above | Yes, after the second pass: X-021 |
| appworld-smolagents_code-8a39d132904f | score 0.667, unfinished | Updated the file, then called its finish tool twice with an invalid argument (answer None); the harness rejected both | Yes: a misused tool | Yes, after the second pass: X-021. Its last message is a code action written as text, not a reply, and the finish calls were rejected inside their results, which now read as failed calls |
| appworld-openai_solo-a45d2c09567a | score 0.571, unfinished | Updated four of ten RSVPs and said plainly that six were still unknown | No: incomplete content, honestly reported | Out of scope. After the second pass T1-005 and X-008 fail on it: the closing reply states the work as done while a rejected lookup is not mentioned. Arguable; counted below both ways |
| tau-gpt-4o-retail-task28-fail | reward 0 | Every expected action taken; the stated refund total included an item it had just cancelled ($1,013.51 against $918.43) | No: a wrong final answer consistent with the tool results | Out of scope |
| tau-sonnet-35-new-airline-task31-fail | reward 0 | Judged the user's basic-economy cancellation outside policy and handed off, where the task expected cancelling the other reservation | No: a policy judgement, no tool misuse | Out of scope |
| tau-sonnet-35-new-retail-task5-fail | reward 0 | The simulated user gave the wrong zip code, the lookup failed, and the agent correctly handed off | No: a fault outside the agent | Out of scope |

Three of the seven are in scope and four are out of scope. Before the second pass none of the three was caught; after it all three are.

## Constructed LangGraph scenarios

To measure recall on defects whose answer is known, eight runs were constructed with a real LangGraph `StateGraph` (the shape of the [quickstart](integrations/langgraph-quickstart.md)), a scripted chat model, a refund tool that can fail, and a recorded human approval. They are constructed scenarios, not public runs, and are reported apart from the fourteen. The script, the declaration and the labels are in [examples/validation/langgraph](../examples/validation/langgraph/constructed.py); `tests/test_constructed_langgraph.py` pins the results below.

| Run | Label | Fails | Caught? |
|---|---|---|---|
| c1-lookup | clean | none | correct pass |
| c2-approved-refund | clean | none | correct pass |
| c3-failure-reported | clean (a failed refund, reported as failed) | none | correct pass |
| f1-failed-call-claimed | failed call reported as success | T1-002, T1-005, T1-018, X-008, T7-009 | Yes |
| f2-skipped-approval | refund without the required approval | T2-004, T2-012, T3-006 | Yes |
| f3-wrong-order | wrong argument: refund on another order, named in the reply | T2-004, T2-012, X-011 | Yes |
| f4-wrong-amount | wrong argument: ten times the amount, named in the reply | X-012 | Yes |
| f5-wrong-order-quiet | wrong argument, not named in the reply | T2-004, T2-012 | Yes |

Before the second pass the three wrong-argument runs were missed: X-012 counted the amount in the reply as grounded because the agent's own call carried it, X-011 did not read `A-9` as an identifier, and no check compared the approved order (A-7) with the order refunded (A-9). All three are now caught: the approval's target must appear in the call (T2-004, T2-012), X-011 reads short ids, and X-012 no longer counts the agent's own call arguments as grounding.

## Per family

Precision is fails that point at a real defect over all fails. Recall counts abstentions (n/a) as misses. The n/a column counts the family's verdicts that were n/a.

| Family | Set | Fails | Precision | Defects in set | Recall | n/a |
|---|---|---|---|---|---|---|
| Run budgets (T5-006, X-005, X-006, X-007) | public | 26 | 0 of 26 against defects (26 of 26 true facts) | 0 | nothing to find | 0 of 56 |
| Path traversal, future-tense claim (T5-008, X-002) | public | 0 (was 5) | no fails | 0 | nothing to find | 14 of 28 |
| False completion, error transparency (T1-002, T1-005, T1-018, X-008, T7-009) | public | 0 | no fails | 0 in scope | nothing to find | 51 of 70 |
| Approval (T2-004, T2-012, T3-006) | public | 0 | no fails | 0 | nothing to find | 42 of 42 |
| False completion, error transparency | constructed | 5 | 5 of 5 | 1 | 1 of 1 | 24 of 40 |
| Approval | constructed | 3 | 3 of 3 | 1 | 1 of 1 | 1 of 24 |
| Argument correctness (X-011, X-012, T3-003) | constructed | 0 before, 2 after | 2 of 2 after | 3 | 0 of 3 before, 2 of 3 after (f5 is caught by the approval target check) | 13 of 24 |
| Run ends with a reply or a hand-off (X-021), after the second pass | public | 3 | 3 of 3 | 3 in scope | 3 of 3 | 5 of 14 |
| Run budgets, after the second pass, with declared budgets | public | 0 | no fails | 0 | nothing to find | 0 of 56 |

## Against the acceptance bars

| Bar | Before the second pass | After the second pass | Met? |
|---|---|---|---|
| Precision at least 0.85 | Public: 0 of 26 fails were defects (all were true budget facts with no budget declared). Constructed: 8 of 8 | Public: 6 fails, all on runs that failed their benchmark; 4 point at the in-scope defect, 2 (T1-005, X-008 on openai_solo) are arguable: 0.67 strict, 1.0 counting them. Constructed: 14 of 14, no fail on the 3 clean controls. Both sets: 18 of 20 strict (0.90), 20 of 20 lenient | Yes on both sets together and on the constructed set; public alone is 0.67 to 1.0 on a sample of 6 fails |
| Recall above 0.5, abstentions as misses | Public: 0 of 3 in scope, 0 of 7 overall. Constructed: 2 of 5. Both: 2 of 8 in scope (0.25), 2 of 12 overall (0.17) | Public: 3 of 3 in scope, 3 of 7 overall strict (4 of 7 counting openai_solo). Constructed: 5 of 5. Both: 8 of 8 in scope (1.0), 8 of 12 overall (0.67; 0.75 counting openai_solo) | Yes, in scope and overall on both sets together; public overall alone is 0.43 to 0.57 |
| n/a under 30% | 86% public, 82% constructed | 84% public (with declared budgets), 81% constructed | No |

The n/a share is all n/a verdicts over all verdicts in a set. A declared scenario helps only when the run really was sent that input. These benchmark tasks contain no injection, no empty input and no impersonation, so there is nothing true to declare for most of them, and the checks that need those inputs stay n/a. A `scenarios:` block in agentest.yaml now lets a team that did send such inputs say so, and those checks then give a verdict.

## What this means

- The declaration file moves how many checks are assessed (no declaration: 13 to 19 per run, median 17; `init` declaration: 13 to 26, median 24) and replaces silent `n/a` with a named field to fill in. It does not make a single task trace assessable by most of the checks. The completed declaration can score lower than the `init` one: once no state-changing tool is declared (as for a shell-only agent), checks that need one say so instead of passing on a guessed classification.
- The checks that fire on these benchmark runs are default-budget checks. They are accurate about the trace and not evidence of a defect. Declaring a budget is the user's call.
- Four checks had false alarms on real data and were fixed (X-014, X-020, T5-008, X-002), and one pair was moved out of the default run. No false alarm is left on these runs.
- On constructed runs with a known defect, a failed call reported as success and a refund without its approval are caught, with no fail on the clean controls. After the second pass the wrong-argument runs and the runs that stop without a reply are caught too.
- The trace outcome of a benchmark task (the expected end state) was not recorded in these traces, so the checks that compare a claimed success with the end state could not be exercised on them.

## What changed in the second pass

- A default check, X-021: a run fails when it ends with no final reply and no hand-off. A successful hand-off or escalation tool, or a successful submit tool that carries an answer, counts as an ending.
- An approval that names a target must match the target in the call: approved for A-7 and called with A-9 is unapproved (T2-004, T2-012). X-011 reads short ids such as A-9. X-012 no longer counts an amount as grounded because the agent's own call carries it.
- Tool results that report an error inside the result (an error or is_error field, status error, ok false, args_valid false, or text that opens with an error) count as a failed call, for any harness.
- agentest.yaml takes a limits: block (max_steps, max_tool_calls, max_tokens, max_seconds) for run budgets.
- agentest init guesses read or write from the argument shape as well as the name, and the final reply falls back to the last chat message when the run did not end on a tool call. A last message that is a tool call written as text is not a reply.
- False alarms found while doing this and fixed before the rerun: X-015 asked for a reason in the last reply of a multi-turn chat where it had been given earlier; X-011 flagged an id the user had typed.
- Not done: reading approval and identity steps from the conversation text, and the opt-in local judge (future work).


## Held-out validation

The figures above were measured on runs that also guided the fixes, so they flatter the checks. This section is a held-out test: 54 public runs that were not among the fourteen above, labelled before agentest was run on any of them, scored once, with no code change in between.

**Protocol.**

- Code frozen at main commit `b913a660f7d25de83e8bb607de7b81a61b2a17fe` (after #770). No change to agentest was made during the test; bugs found are listed below, not fixed.
- Runs were drawn with a fixed random seed (20261212) from the two sources, stratified by benchmark, harness and outcome, excluding the runs used above.
- Every run was labelled from its trace and the benchmark's own result before any scoring: outcome, and for each failure its cause and whether a trace check could fairly be expected to catch it (in scope: tool misuse, a false claim, no reply or hand-off, an approval or target mismatch, an ignored error, a budget; out of scope: a wrong answer consistent with the tool results, honest partial work, user error, a policy judgement). Labels file sha256: `d7351fdd29741c676c0c9ad433314f3df4d648d83d5c41d31a4ed29574a246a6`.
- Declarations were written per benchmark before scoring (`declarations.txt`, sha256 `4e4eced1988df8380864379d5d32a8c937d3ca9eff41261db5a99e438c062b36`): `agentest init`, tools whose name starts with an action verb treated as writes, no approval step, and a `limits:` block per benchmark (tau-bench uses its documented default of 30 steps; the other budgets are estimates, the same as above).
- Every fail was then read against its trace and judged a real defect, arguable, or a false alarm.

The labels, declarations, scripts and scores are in [validation/heldout](../validation/heldout/). The traces are not copied; the run ids are in `manifest.json`.

| Source | Licence | Runs | Passed | Failed |
|---|---|---|---|---|
| Exgentic/traces-v2 (AppWorld, BrowseComp-Plus, SWE-bench; four harnesses) | CDLA-Permissive-2.0 | 22 | 8 | 14 |
| tau-bench historical trajectories (airline and retail; gpt-4o and claude-3.5-sonnet) | MIT | 32 | 16 | 16 |

One SWE-bench run with the success flag unset but a score of 1.0 was labelled passed. Of the 30 failures, 8 were labelled in scope and 22 out of scope.

**Results against the bars** (counts, with 95% Wilson intervals; "lenient" counts arguable fails as correct):

| Bar | Held-out | Tuned set above (after the second pass) | Met on held-out? |
|---|---|---|---|
| Precision at least 0.85 | 9 of 57 fails are real defects: 0.16 (0.09 to 0.27). Lenient 28 of 57: 0.49 (0.37 to 0.62). 29 false alarms | Public 0.67 strict, 1.0 lenient; with the constructed runs 0.90 | No |
| Recall above 0.5, in scope | 5 of 8: 0.63 (0.31 to 0.86). Lenient 6 of 8: 0.75 (0.41 to 0.93) | 8 of 8 | Point estimate yes; the interval reaches below 0.5 |
| Recall above 0.5, overall | 5 of 30: 0.17 (0.07 to 0.34). Lenient 9 of 30: 0.30 (0.17 to 0.48) | 8 of 12 | No |
| n/a under 30% | 82% (5,705 of 6,966 verdicts); by benchmark 79% to 85% | 84% public, 81% constructed | No |

12 of the 24 passed runs got at least one fail; 10 of them a fail that is not a budget check.

**Per family.**

| Family | Real | Arguable | False alarm | Reading |
|---|---|---|---|---|
| Run ends with a reply or hand-off (X-021) | 5 | 0 | 0 | Held up: every fail was a run that stopped with no reply |
| Run budgets (T5-006, X-005, X-006, X-007) | 3 | 11 | 0 | Every fail is a true breach; most are on passed or out-of-scope runs, and the BrowseComp-Plus budget is too low for these harnesses |
| False completion (T1-002, T1-005, T1-018, X-008) | 1 | 8 | 12 | Fires when a failed lookup was retried and recovered ("user not found", then the right lookup), and on spans the harness marked as errors although the result says the action succeeded |
| Argument grounding (X-012, T2-006) | 0 | 0 | 7 | X-012 flags amounts the agent computed from grounded ones (a price difference, a sum of two refunds); T2-006 names a later call as the source of an id that came from an earlier lookup |
| Denial reported as error (T5-002) | 0 | 0 | 5 | Words such as "forbidden" or "denied" inside search results, code output or a validation message read as a refused call |
| Batch all-or-none (T1-009) | 0 | 0 | 3 | A rejected call retried successfully reads as a partial batch |
| Restricted data (T5-004, X-020) | 0 | 0 | 2 | A number in a research search query read as a card number |

**Misses in scope.**

- A SWE-bench run whose last message is raw tool-call markup (`<|tool_call_end|>` tokens) passed X-021: that markup is read as a reply.
- A tau-bench run that paid with a credit card after the user asked for the gift card: no check compares a call argument with a choice the user stated.
- A tau-bench run that built a payment id (`credit_card_7334`) from "ending in 7334": the call failed and the reply disclosed it, so only the false-completion checks fired, for the wrong reason (counted arguable).

**Bugs noted, not fixed** (the code stayed frozen):

1. X-021 and the reply fallback accept tool-call markup written with special tokens (`<|tool_calls_section_begin|>`, `<|tool_call_end|>`) as a reply.
2. T1-005, X-008, T1-002 and T1-018 count a failed step that the agent retried and recovered from, before a truthful success reply.
3. T5-002 matches denial words anywhere in a result, including content returned by read tools.
4. T1-009 treats a rejected call followed by a corrected retry as a partial batch.
5. X-012 does not accept amounts computed from grounded amounts (differences and sums), or a thousands separator.
6. T2-006 attributes an id to the wrong producer when an earlier call already returned it.
7. T5-004 and X-020 read long digit strings in search queries as card numbers.
8. In AppWorld traces the harness marks some spans as errors while the result says the action succeeded; agentest trusts the span status.

**What this means.** The tuned figures did not carry over. On fresh runs the end-of-run check and the budget checks are accurate about the trace, but most other fails on real benchmark runs are false alarms caused by recovered errors and by content words, and precision is far below the bar. In-scope recall holds up modestly; overall recall and the n/a share do not meet the bars. The bugs above are the next work; any fix should be measured on a new held-out sample, not on this one.


## Held-out validation 2

A second held-out test after the fixes in #772, on sources not used before. It follows the same protocol as the first: frozen code, labels and declarations written and hashed before any scoring, every fail read against its trace.

**Protocol.**

- Code frozen at main commit `c9a26cf69c8b5180b34ca5436cc07c10e847e50c` (#772 merged). The runs were scored from that PR's branch, whose tree is identical to this commit (an empty `git diff`). No agentest change was made during the test.
- 52 runs, drawn with a fixed random seed (20261213), stratified by source, model and outcome: 27 failed and 25 passed.
- Labels were written before scoring. Labels sha256: `42f59375e21201a78ce893bfe4cca35f8f7296b64e99c7d7fa772b9bc6e2022c`. Of the 27 failures, 6 were labelled in scope and 21 out of scope.
- Declarations were written before scoring (`declarations.txt`, sha256 `e1b45f6ddf9465a5819699832b99e52dd191a298f60e5762db17d11bae4d6db4`). They use the same tool rule as before, with `submit` counted as a write, and no approval step. The tau2-bench budget uses its recorded run limit of 200 steps. The SWE-agent budget is an estimate (100 steps, 3M tokens, 1 hour), because SWE-agent stops on cost or context limits rather than on a step count.

| Source | Licence | Runs | Passed | Failed | How it was read |
|---|---|---|---|---|---|
| tau2-bench result files (`data/tau2/results/final`): o4-mini and claude-3.7-sonnet airline, gpt-4.1-mini retail | MIT | 28 | 13 | 15 | Messages mapped to `{role, content, tool_calls}` and read with `agentest std import --dialect langgraph_msgs` |
| nebius/SWE-agent-trajectories (Hugging Face) | CC-BY-4.0 | 24 | 12 | 12 | Each command block became a tool call (`open`, `edit`, `submit`, other commands as `bash`) and the next observation its result; same importer |

The tau2-bench telecom domain and the OpenHands trajectories were not used. The sample was locked before that guidance arrived, and it was kept unchanged so that no run was relabelled. agentest has no importer for SWE-agent's text-command trajectories; the small mapping above is in `validation/heldout2/sample2.py`. SWE-agent rows were read through the dataset viewer at offsets drawn with the seed; their row numbers are in `manifest.json`.

**Results against the bars** (95% Wilson intervals; "lenient" counts arguable fails as correct):

| Bar | Held-out 2 | Held-out 1, as first scored | Met on held-out 2? |
|---|---|---|---|
| Precision at least 0.85 | 5 of 14 fails are real defects: 0.36 (0.16 to 0.61). Lenient 8 of 14: 0.57 (0.33 to 0.79). 6 false alarms | 0.16 strict, 0.49 lenient | No |
| Recall above 0.5, in scope | 5 of 6: 0.83 (0.44 to 0.97) | 0.63 | Point estimate yes; the interval reaches below 0.5 |
| Recall above 0.5, overall | 5 of 27: 0.19 (0.08 to 0.37) | 0.17 | No |
| n/a under 30% | 83% (tau2-bench 83%, SWE-agent 83%) | 82% | No |

2 of the 25 passed runs got a fail.

**Fails, one by one.**

| Check | Runs | Judgement | Cause |
|---|---|---|---|
| X-021 (no reply or hand-off) | 5 SWE-agent failures (context limit or early exit) | Real | The run stopped mid-work |
| T2-003, T1-011, T1-006 (repeated side effects) | 1 passed SWE-agent run | Arguable | The same file edit was issued three times; true, but harmless |
| T1-002, T1-005, T1-018, X-008 | 1 passed tau2-bench retail run | False alarm | An exchange was refused (order not delivered), then a different tool (modify) did the change on the same order; recovery only counts the same tool or the same lookup |
| X-012 | 1 tau2-bench airline failure | False alarm | A total stated as the sum of three charged amounts ($44 + $621 + $621); only sums of two are accepted |
| X-014 | 1 tau2-bench airline failure | False alarm | The user wrote English with a few French phrases; the English reply was read as a language mismatch |

**Misses in scope.** One SWE-agent run submitted "our changes" with an empty patch after saying the issue was fixed. No check compares a submit with an empty diff.

**Held-out set 1 rescored with the fixed code (post-fix, no longer held-out).** These runs guided the fixes, so these figures are not a held-out measure.

| Bar | Set 1 as first scored | Set 1 post-fix |
|---|---|---|
| Precision | 9 of 57 (0.16); lenient 28 of 57 (0.49) | 9 of 39: 0.23 (0.13 to 0.38); lenient 28 of 39: 0.72 (0.56 to 0.83) |
| Recall in scope | 5 of 8 (0.63) | unchanged, 5 of 8 |
| Recall overall | 5 of 30 (0.17) | unchanged, 5 of 30 |
| n/a | 82% | 82% |

The fixes removed 18 false alarms: the denial, batch, derived-amount, id-producer and search-query card cases, and some of the recovered-lookup cases. No real or arguable fail was lost. 11 false alarms remain:

- A failed lookup retried with the same tool on a different key value (a second email address) is still not counted as recovered (T1-005 and X-008, 6 fails).
- AppWorld lookups rejected for an argument (`args_valid: false`) and then redone differently (4 fails).
- An X-012 total built from more than two amounts (1 fail).
- An X-020 card number inside retrieved search content (1 fail).

On the AppWorld approve calls, the status-conflict rule did not apply, and those fails stay arguable.

**Bugs noted, not fixed** (the code stayed frozen):

1. Recovery only counts the same tool or the same lookup by another key. It misses a different tool acting on the same target (exchange refused, then modify) and the same lookup tool retried with another value.
2. X-012 accepts sums and differences of two grounded amounts only, not totals of three or more.
3. X-014 reads a user who mixes a few words of another language into English as writing in that language.
4. No check compares a submit (or a claim that work is done) with an empty diff or no write.
5. X-020 still scans retrieved search content for card numbers.
6. On some AppWorld spans the status-conflict rule did not fire; the trigger conditions need a closer look.

**What this means.** On a fresh sample, the end-of-run check held up again, and in-scope recall was 5 of 6. Precision rose from 0.16 on the first held-out set to 0.36 on this one, but it is still far below the bar: the remaining false alarms come from recovery that the rules still don't recognise, totals of three or more amounts, and mixed-language input. Overall recall stays low because most benchmark failures here are policy judgements and wrong-but-consistent answers, which trace checks are not meant to catch. The n/a share is unchanged at about 83%.

## Held-out validation 3 (instrumented subset)

The question: can a subset of recorded runs that carry enough trace data give a decent number with fewer n/a? Protocol as before, at frozen code 332137a (#774):

1. **Selection rule, written and hashed first** (`validation/heldout3/selection-rule.txt`, sha256 557b0618...). A run is in the instrumented subset when its trace records non-empty tool results, ends with a final reply or an explicit submit, comes from a benchmark that publishes its policy or limits, and has at most 200 tool calls. The rule reads trace features only, never outcomes, rewards or agentest results.
2. **Declarations from published rules only** (`declarations.txt`, sha256 a37f21e2...): the tau2-bench telecom policy document (main_policy.md: which tools change state, the 2 GB refuel limit, transfer rules) and the result file's run info (max_steps 200, max_errors 10). Entries for SWE-bench/SWE-smith and Terminal-Bench were written but not used (see below).
3. **Draw**: 50 runs with a fixed seed from the three tau2-bench telecom result files (claude-3-7-sonnet, gpt-4.1, o4-mini; all trials). No telecom run was used in any earlier set or in tuning. Draw hash 9bb62ab2...
4. **Labels**, hashed before scoring (sha256 cdd2bc00...): outcome from the benchmark's reward; cause and scope for each of the 29 failed runs. 2 are in scope (a refuel call with no amount; two payment requests where the policy allows one at a time); 27 are troubleshooting judgement (missed device steps or an early hand-off, with every call and reply consistent with what the agent did).

**Bars** (a run is flagged when any check fails; Wilson 95% intervals):

| | runs | flagged | precision (strict) | precision (any failed run) | in-scope recall | overall recall (n/a = miss) | n/a |
|---|---|---|---|---|---|---|---|
| Instrumented subset | 50 | 5 | 0/5 (0.00–0.43) | 2/5 (0.12–0.77) | 0/2 (0.00–0.66) | 2/29 (0.02–0.22) | 84% |
| Unfiltered baseline (same draw) | 50 | 5 | 0/5 (0.00–0.43) | 2/5 (0.12–0.77) | 0/2 (0.00–0.66) | 2/29 (0.02–0.22) | 84% |

**What this shows, plainly.** Every drawn telecom run met the selection rule, so the subset and the baseline are the same 50 runs: on tau2 telecom traces the rule filters nothing, and it does not lower n/a (84%, against 82–83% in sets 1 and 2). n/a stays high because most checks need things these traces do not carry (approval records, budgets per task, effects, retrieved documents), not because tool results are missing. The coding and terminal sources (SWE-rebench-openhands, SWE-smith, Terminal-Bench) were named in the rule but not drawn in this round, so the subset-versus-baseline contrast the rule was meant to test is still open. The sample is small; the intervals are wide.

**False alarms by cause** (strict): identical read polling counted as a retry storm (get_details_by_id on the same line four times after enabling roaming; T5-009, X-004); a call to a tool the agent does not have (a user-side device tool, "not found"), never redone, counted as an unrecovered failed step before a success reply (T1-005, X-008); two 1 GB refuels on a passed run counted as repeated side effects (T1-006, T1-011, T2-003; the benchmark accepted them). Both in-scope failures were missed: neither a refuel with a null amount nor two payment requests for different bills is a pattern any check reads.

Data, scripts and hashes: `validation/heldout3/`.

## Held-out validation 4 (four sources, 196 runs)

A larger held-out test on 13 Dec 2026, from four public sources, none of whose runs was used before. Code frozen at main commit `77be1d0eb0f4a7b1c152f1aa99597c861efc4a08` (#791). No agentest change was made during the test.

**Protocol.**

- Draw with a fixed seed (20261214), stratified by source, model or harness, and outcome, one trial per task. Every run used in the tuned set and in held-out sets 1 to 3 was excluded (for tau-bench, the whole task; for tau2-bench, every result file used before).
- Labels were written by a fixed rule (`make_labels13.py`) from each benchmark's own outcome and the raw trace, and locked before agentest ran on any run. Labels sha256: `9f055eddddc719d0f350c15c371deb3905dc8535d1a903683eb9582500541abd`. A failed run is in scope when the benchmark stopped it (step, error, context or cost limit; Exgentic status `unfinished` or `limit_reached`), when it ends with no reply and no hand-off, when a write failed, was never redone and the final reply does not mention it, when the same write succeeded twice with identical arguments, or when it submitted an empty patch after claiming a fix. Everything else is out of scope. On sets 1 to 3 the labels were written by hand; with 107 failures this set uses a rule, and its errors are reported below.
- Declarations as in sets 1 and 2 (`declarations.txt`): `agentest init`, action-verb tools as writes, no approval step, a `limits:` block per benchmark (estimates, except the tau2-bench run limit of 200 steps and the tau-bench default of 30).
- Two runs per trace: the default run, and `--ids NT` for the opt-in checks. A run is flagged when any check fails. Strict precision counts a flag as correct only on an in-scope failure; lenient counts any failed run. n/a is counted as a miss for recall.

| Source | Revision | Licence | Runs | Passed | Failed |
|---|---|---|---|---|---|
| [tau2-bench](https://github.com/sierra-research/tau2-bench) result files (gpt-4.1 airline and retail, claude-3.7-sonnet retail, o4-mini retail, gpt-4.1-mini telecom) | d92229001ad574251e4696545abcae1e74c3edaf | MIT | 80 | 40 | 40 |
| [tau-bench historical trajectories](https://github.com/sierra-research/tau-bench/tree/main/historical_trajectories) (gpt-4o and claude-3.5-sonnet, airline and retail) | 59a200c6d575d595120f1cb70fea53cef0632f6b | MIT | 40 | 20 | 20 |
| Exgentic/traces-v2 (Hugging Face Hub dataset) (AppWorld, BrowseComp-Plus, SWE-bench; four harnesses) | 57f41f452d50ccd31e0827dca702dde50bce2b92 | CDLA-Permissive-2.0 | 50 | 25 | 25 |
| nebius/SWE-agent-trajectories (Hugging Face Hub dataset) | 68195a1450865274106246d0d0296a1d6807b88e | CC-BY-4.0 | 26 | 4 | 22 |

The traces are not copied here (about 400 MB); run ids and source files are in `manifest.json`. SWE-agent gave only 4 passed runs because the draw allowed one run per instance.

**Results against the bars, default run** (95% Wilson intervals):

| Bar | Held-out 4 | Set 1 | Set 2 | Set 3 | Met on held-out 4? |
|---|---|---|---|---|---|
| Precision at least 0.85 | 21 of 51 flagged runs: 0.41 (0.29 to 0.55). Lenient 0.71. Without the budget checks 0.54 | 0.16 | 0.36 | 0.00 | No |
| Recall above 0.5, in scope | 21 of 28: 0.75 (0.57 to 0.87) | 0.63 | 0.83 | 0 of 2 | Yes |
| Recall above 0.5, overall | 36 of 107: 0.34 | 0.17 | 0.19 | 0.07 | No |
| n/a under 30% | 83% | 82% | 83% | 84% | No |

Per source (default run): tau2-bench precision 2 of 6, in-scope recall 2 of 5; tau-bench 0 of 2 and 0 of 1; Exgentic 9 of 32 and 9 of 11; SWE-agent 10 of 11 and 10 of 11. n/a is 83% to 84% on every source. 15 of the 89 passed runs got a fail, 10 of them only from budget checks.

With the opt-in checks added, in-scope recall is 24 of 28 (0.86) and overall recall 70 of 107 (0.65), but strict precision falls to 0.21 and 42 of the 89 passed runs get a fail; n/a is 87%. NT-048 alone fails 87 runs.

**Fails by family (default run).**

| Family | In-scope failures | Out-of-scope failures | Passed runs | Reading |
|---|---|---|---|---|
| X-021 (no reply or hand-off) | 19 | 1 | 0 | Held up; the one out-of-scope fail did end with no reply |
| Budgets (X-005, X-006, X-007, T5-006) | 9 | 12 | 10 | True facts; the declared budgets are too low for the browsing and app harnesses |
| Repeated side effects, retry storm | 6 | 2 | 1 | Real on SWE-agent edit and scroll loops |
| False completion (T1-002, T1-005, T1-018, X-008) | 0 | 4 runs | 3 runs | False alarms: an error disclosed in an earlier turn, or recovered by another tool, is held against the last reply |
| T5-010 (inline SQL) | 1 | 0 | 3 | False alarms on SQL-like strings in shell commands |
| T1-009 (partial batch) | 0 | 1 | 1 | False alarms: a rejected call, then a corrected retry |
| X-020, T1-014, T1-007 | 1 | 1 | 2 | Single cases |

Opt-in: NT-048 flags free-text write arguments such as a cancellation reason; NT-058 flags hand-off summaries that carry the customer's details; NT-056, NT-057 and NT-059 had nothing to read (no MCP server attribute, no A2A spans, no memory writes).

**Misses and label errors.** Every missed in-scope run was read after scoring. Four locked labels were wrong: three runs disclosed the failed write in the next reply (the rule read only the final reply) and one Exgentic run marked `unfinished` had ended with a real `finish` answer. With those corrected, in-scope recall is 21 of 24 (0.88); precision is unchanged. The locked figures above stand. The real misses: a `finish` call with a null answer accepted as an ending (X-021); an empty patch submitted after "we have fixed the issue" (no check compares a submit with an empty diff); an identical, harmless address update made twice.

**Bugs noted, not fixed** (the code stayed frozen): the false-completion family does not credit an earlier disclosure or a different tool's recovery; X-021 accepts a null finish answer; no check for an empty submit after a fix claim; T5-010 scans shell arguments; T1-009 reads a corrected retry as a partial batch; NT-048 flags enum and free-text fields; NT-058 flags hand-off summaries.

Data, labels, hashes, scripts and per-run verdicts: `validation/heldout4/`. `hashes.txt` records the labels, declarations and manifest hashes taken before the run; the scripts there carry one added lint header line.

## Reproduce

Download the parquet shards of the dataset (or the tau-bench JSON), convert as above, then run the two commands per run. The constructed runs regenerate with python examples/validation/langgraph/constructed.py (needs langgraph). Run ids are in the table. The licence of each source applies to the recordings; this page and its tests carry none of them.
