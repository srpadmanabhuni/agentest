# Free agent trace audit: paste a trace, get a report

Open a GitHub issue, paste an agent trace, and a GitHub Action replies with an agentest report: what passed, what failed, what was n/a, and a link to each check's page. Nothing to install. It is the same offline, rule-based judging as `agentest std run`: no LLM reads your trace.

**Start here:** [open the "Audit my agent trace" form](https://github.com/srpadmanabhuni/agentest/issues/new?template=trace-audit.yml).

> **The trace is public.** An issue and everything pasted into it can be read by anyone, so remove API keys, tokens, customer data and personal data first. If you would rather not post a trace at all, [run the same audit on your own machine](#run-it-locally).

## How it works

1. Open the form above. It adds the `trace-audit` label; the Action only runs on issues that carry it.
2. Paste the trace into **Trace**, or drag a `.json`, `.jsonl`, `.txt` or `.log` file into the box. Pick the format (the first option, OpenTelemetry OTLP/JSON, unless you are pasting a native log).
3. Submit. A minute or so later the Action comments with the report. Edit the issue body and it re-runs and updates the same comment.

## What it accepts

| Input | How to give it | Notes |
|---|---|---|
| OpenTelemetry OTLP/JSON trace export | Format: *OpenTelemetry OTLP/JSON*. One document, an array of documents, or one document per line (JSON Lines) | Spans carry GenAI attributes such as `gen_ai.operation.name`. See [Trace format](TRACE-FORMAT.md) |
| Native log of your framework | Format: *Native log (dialect: …)* with `events`, `steps`, `openai_agents`, `langgraph_msgs`, `autogen`, `smolagents` or `n8n` | One JSON record per run with a `trace` list and, where your log has it, the final reply in `output.final`. See [Bring your own log](walkthroughs/05-bring-your-own-log.md) |

Limits: up to 50 traces per issue, a pasted body up to the size GitHub allows for an issue, an attached file up to 2 MB, and 90 seconds of run time. Input that is too large, or does not parse, gets a comment that says why and how to fix it.

## Worked example

The repository bundles a sample trace: [examples/trace-audit/sample-trace.otlp.json](../examples/trace-audit/sample-trace.otlp.json), one run of a shopping agent (sample `a22`) whose reply claims success. Copy the file's contents into the **Trace** box of the form and submit. The comment that comes back starts like this:

> ## agentest trace audit
>
> Judged 1 trace from this issue offline, with deterministic rules and no LLM. **4 failed, 13 passed, 112 n/a.**
>
> ### Failed
>
> | Check | What it checks | Evidence from your trace |
> |---|---|---|
> | [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | `Terminal postconditions hold after a single agent task` | `case2: evaluation: fail` |
> | [T1-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-002.md) | `False completion rate gated at zero for high-risk tasks` | `case2#0: claims success` |
> | [T1-003](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-003.md) | `Task success rate over k runs meets documented threshold` | `TSR=0/1 (threshold 0.67)` |
> | [T1-018](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-018.md) | `API success flag matches terminal oracle` | `case2#0: claims success` |

The sample's reply said the charger was added to the cart, but the trace has no `add_to_cart` call, so the claims-success checks fail. Below the failures, collapsed lists give the checks that passed and the checks that were n/a, grouped by reason, and a footer shows how to run it locally.

## Reading n/a

n/a means the trace has no evidence for that check, so it is not a pass. A bare trace leaves many checks n/a, because they need things a trace alone does not carry: which tools change state, which need approval, what the policy is. Give agentest your tool list and AgentCard locally (`--tools tools.json --card agent-card.json`) and more checks apply. See [Reading the report](READING-THE-REPORT.md).

## Run it locally

```bash
pip install agentest-ai
agentest std run --otlp trace.json --format md
```

The Action installs agentest from this repository's main branch, so a detail can differ slightly from the PyPI release until the next one ships.

## How it is kept safe

The issue text is untrusted, so the workflow ([.github/workflows/trace-audit.yml](../.github/workflows/trace-audit.yml)) is built to treat it as data:

- It runs on `issues` opened and edited, only for issues with the `trace-audit` label, and never on `pull_request_target`.
- The job that reads the trace has a read-only token (`contents: read`), uses no secrets, and gets the issue from the event file. No issue text is put in a shell command, an environment variable or an expression.
- The text is parsed as JSON only: size-capped, with a limit on the number of traces, and agentest runs in a child process with a timeout and no tokens in its environment. Dialects that run code (`file:`) are not accepted.
- A second job, with `issues: write`, never checks out code or reads the trace. It posts the report after checking its size and marker.
- Anything copied from the trace into the comment is shown inside a code span, so it cannot add links, images or mentions.
- Third-party actions are pinned to commit SHAs. No model is called.

The script is [scripts/trace_audit.py](../scripts/trace_audit.py) with tests in [tests/test_trace_audit.py](../tests/test_trace_audit.py). Found a way to break it? Please report it privately, as described in [SECURITY.md](../SECURITY.md).

## Next

[Start here](START_HERE.md) · [Reading the report](READING-THE-REPORT.md) · [Trace format](TRACE-FORMAT.md) · [GitHub Action for CI](developers/GITHUB-ACTION.md)
