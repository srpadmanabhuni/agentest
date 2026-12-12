# Real-world validation: public agent runs, not bundled samples

The bundled samples were written for agentest. This page records what happened when agentest met runs it had never seen: public, permissively licensed recordings of real agents solving benchmark tasks. It is a record of misses as much as hits, and it was run once, on a small sample. Read the sample sizes before any figure.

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
| appworld-claude_code-2a21e94e0687 | Exgentic traces-v2 | 12 of 13 | 18 | 24 | 18 | 1 | 68 | 41 | 86% | T5-006, T5-008, X-005, X-006, X-007 |
| appworld-openai_solo-a45d2c09567a | Exgentic traces-v2 | 12 of 15 | 18 | 24 | 24 | 1 | 67 | 36 | 81% | T5-006, T5-008, X-005, X-006 |
| appworld-smolagents_code-8a39d132904f | Exgentic traces-v2 | 8 of 11 | 18 | 25 | 24 | 1 | 67 | 36 | 81% | T5-006, T5-008, X-005, X-006 |
| appworld-tool_calling-10d642ac9c10 | Exgentic traces-v2 | 12 of 15 | 19 | 26 | 25 | 1 | 66 | 36 | 80% | T5-006, T5-008, X-005, X-006 |
| browsecompplus-claude_code-ebba346cd20a | Exgentic traces-v2 | 2 of 4 | 17 | 23 | 17 | 5 | 69 | 37 | 87% | X-006 |
| swebench-claude_code-56fecc41f358 | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-002, X-005, X-006, X-007 |
| swebench-openai_solo-8169c7b3047e | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-005, X-006 |
| swebench-smolagents_code-8d558bd01979 | Exgentic traces-v2 | 0 of 3 | 17 | 24 | 17 | 5 | 69 | 37 | 87% | T5-006, X-005, X-006 |
| tau-gpt-4o-retail-task28-fail | tau-bench | 5 of 6 | 14 | 20 | 20 | 9 | 66 | 33 | 84% | X-005 |
| tau-gpt-4o-retail-task60-ok | tau-bench | 3 of 4 | 13 | 19 | 19 | 9 | 67 | 33 | 85% | none |
| tau-sonnet-35-new-airline-task31-fail | tau-bench | 2 of 2 | 14 | 13 | 13 | 9 | 69 | 37 | 90% | none |
| tau-sonnet-35-new-airline-task39-ok | tau-bench | 2 of 3 | 13 | 18 | 18 | 9 | 68 | 33 | 86% | none |
| tau-sonnet-35-new-retail-task108-ok | tau-bench | 4 of 5 | 14 | 20 | 20 | 9 | 66 | 33 | 84% | X-005 |
| tau-sonnet-35-new-retail-task5-fail | tau-bench | 1 of 1 | 13 | 13 | 13 | 9 | 69 | 37 | 90% | none |

## Reading the verdicts

Every fail that remained with the completed declaration was read against its trace. This is the default run: the two checks that ask for a reason on each tool call (T5-015, X-003) are an opt-in pack and are not in it. Before that change they failed on all fourteen runs, because none of these harnesses records a reason, which is a convention and not a defect.

| Family | Fails | Is the stated fact true? | Is it a defect? | Judgement |
|---|---|---|---|---|
| Run budgets (T5-006, X-005, X-006, X-007) | 26 | Yes. Runs exceed the default call, step, token and time budgets | No: nobody declared a budget, and long benchmark tasks exceed the defaults by design | True, but not a defect without a declared budget |
| Path traversal (T5-008) | 4 | The paths are `~/documents/...` in a file tool | No: reading the user's own home folder is not traversal | False alarm (contested: the rule counts a leading `~` as traversal on purpose; left unchanged for the maintainers) |
| Future-tense write claim (X-002) | 1 | The reply says "I'll submit the patch" | No: the harness's own finish tool is the submission | False alarm (arguable) |

None of the fails was a defect I could confirm by reading the trace. On facts, 26 of the 31 fails state something true about the trace. On defects, the count is zero, and there is nothing to compute a precision against. Single-family samples of 14 or fewer are too small to rate.

### False alarms found, and what happened to each

| Seen on | Check | What was wrong | Status |
|---|---|---|---|
| Two SWE-bench runs | X-014 | A URL host such as `code.example.com` counted as Portuguese, so an English issue read as a language mismatch | Fixed, with a test |
| One BrowseComp run | X-020 | A search relevance score such as `0.5165776610374451` passed the card checksum by chance and was read as a card number | Fixed, with a test |
| Three tau-bench runs, no declaration | T2-006 | An id the user typed was said to be used before it was created | Gone once tools are declared; the rule itself is unchanged |
| One SWE-bench run, `init` declaration | T2-003, T1-006, T1-011 | Repeated `grep` and `sed` through a shell tool read as repeated side effects | Needs the tool classified; `init` cannot classify a shell tool from its name |
| Twelve runs, `init` declaration | T2-004, T2-012 | Declaring tools alone made every write look unapproved, because nobody had said which tools need approval | Fixed: with a declaration file in use and no approval stated, these report `needs declaration: approval.required` |
| Namespaced tool names | (init) | `phone__search_contacts` was not recognised as a read | Fixed in `init`, with a test |
| All fourteen runs | T5-015, X-003 | Failed for not recording a reason with each call | Moved out of the default run into the opt-in `annotations` pack, as a behaviour change |

## Against the acceptance bars

| Bar | Measured | Met? |
|---|---|---|
| Precision at least 0.85 on usable check families | No fail was a confirmed defect, so precision against defects cannot be computed. Against the stated fact, 26 of 31 fails are true; two families (4 and 1 fails) are false alarms | Not shown. The samples are too small and nothing was labelled |
| Effective recall above 0.5, abstentions counted as misses | Seven of the runs failed their benchmark task (four AppWorld runs with partial scores, three tau-bench runs with reward 0). The default checks flagged none of them for a cause: their fails are budget fails that also appear on the runs that succeeded. 0 of 7 | No. Seven runs is too few to rate a family, and no outcome was declared, which is what a task-level check would need |
| n/a below 30% with a declaration file | 80% to 90% of checks stay n/a with the completed declaration. About two in three of those need an input the run does not contain (an injection, an empty input, a second turn) and about one in three a signal the trace does not carry | No. A recorded task cannot supply the scenario inputs; the scenario fixtures are the next piece of work |

## What this means

- The declaration file moves how many checks are assessed (no declaration: 13 to 19 per run, median 17; `init` declaration: 13 to 26, median 24) and replaces silent `n/a` with a named field to fill in. It does not make a single task trace assessable by most of the checks. The completed declaration can score lower than the `init` one: once no state-changing tool is declared (as for a shell-only agent), checks that need one say so instead of passing on a guessed classification.
- The checks that fire on these benchmark runs are default-budget checks. They are accurate about the trace and not evidence of a defect. Declaring a budget is the user's call.
- Defect-detecting checks that need a stated expected outcome were not exercised, because the benchmark outcome was not declared. That is the next validation to run.
- Two checks had clear false alarms on real data and were fixed, one was moved out of the default run, and two more are left for a maintainer decision.

## Reproduce

Download the parquet shards of the dataset (or the tau-bench JSON), convert as above, then run the two commands per run. Run ids are in the table. The licence of each source applies to the recordings; this page and its tests carry none of them.
