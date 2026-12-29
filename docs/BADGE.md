# Add a "tested with agentest" badge to your README

One command judges your own agent traces, prints the result and writes a badge for your README. It runs offline on the same install, with no API key and no extra package.

## Add the badge to your repo

If your project checks its agent traces with AiEnsured agentest, an Agentic AI Testing platform, you can show it with this static badge. It needs no scan and no committed file:

[![trace-tested with agentest](https://img.shields.io/badge/trace--tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)

```markdown
[![trace-tested with agentest](https://img.shields.io/badge/trace--tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)
```

To run the same checks on every pull request, add the agentest GitHub Action to a workflow:

```yaml
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          otlp: traces/*.otlp.jsonl
          fail-on-fail: "false"   # optional: report only, never fail the build
```

The action installs `agentest-ai` from PyPI and writes the verdicts to the job summary. See [agentest-action](https://github.com/srpadmanabhuni/agentest-action).

## 1. Install

```bash
pip install agentest-ai
```

Python 3.11 or newer.

## 2. Scan your traces

```bash
agentest scan traces.otlp.jsonl
```

You can also pass a folder, and `agentest scan` finds the trace files in it; with no path at all, `agentest scan` searches the current folder (new on `main`, in the next patch release of `agentest-ai`). Otherwise, pass the OpenTelemetry GenAI trace file(s) your agent writes (OTLP/JSON `.json` or `.jsonl`, or OTLP/protobuf `.pb`). `scan` is the same run as `agentest std run --otlp`: the same checks and the same verdicts, plus the badge. The output ends like this:

```text
otlp_agent: 20 pass, 1 fail (T5-007)
total: 20 pass, 1 fail, 108 n/a over 1 agent(s) (examples)

badge written to agentest-badge.svg
Add it to your README (commit the file next to it); it links to the agentest repository:

  [![agentest](agentest-badge.svg)](https://github.com/srpadmanabhuni/agentest)

Or the fixed badge, which says you run agentest whatever the result:

  [![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)
```

The run above is the sample in a clone of this repository (`agentest scan examples/first_trace/trace.otlp.json --tools examples/first_trace/tools.json`). Your numbers will differ.

## 3. Paste the badge into your README

Commit `agentest-badge.svg` next to your README, then paste the first snippet:

```markdown
[![agentest](agentest-badge.svg)](https://github.com/srpadmanabhuni/agentest)
```

The badge is a small self-contained SVG, with no request to any other site. The left side says `agentest`. The right side says your result: `0 fail` on green when every measured check passes, `N fail` on red, or `no run` on grey when nothing was measured. The same run always writes the same bytes. The link sends readers to the agentest repository.

If your README lives in a sub-folder, change the path in the snippet, or write the file somewhere else with `--badge-out docs/agentest-badge.svg`.

## Your trace is not OpenTelemetry yet

If your traces are exports from Langfuse, LangSmith, Phoenix or OpenTelemetry, add `--from`; the files are converted in memory first:

```bash
agentest scan --from langfuse export.json
```

For other frameworks, convert the log first with `agentest std import`; see [Scan your agent in 2 minutes](SCAN-IN-2-MINUTES.md).

## Options

| Option | What it does |
|---|---|
| `--badge-out FILE` | Where to write the SVG (default `agentest-badge.svg`). |
| `--badge-json FILE` | Also write a shields.io endpoint badge JSON from the result, for a live badge (new on `main`, in the next patch release of `agentest-ai`). |
| `--card FILE`, `--tools FILE`, `--declaration FILE` | Optional A2A AgentCard, MCP `tools/list` and agent declaration, which unlock more checks. |
| `--ids T5,T6-002`, `--pack NAME`, `--config FILE` | Limit or configure the run, as for `std run`. |
| `--strict` | Exit 1 when any check fails, so a CI job can gate on it. The badge is written either way. |
| `--max-na N` | Exit 1 when more than N checks that apply to the run are n/a. |

Without `--strict`, `scan` exits 0 when the run completes. A bad path or bad input exits 2 and writes no badge.

## What the badge means

The result badge shows the result of your last scan. It is a statement about your own traces and the checks agentest ran on them, not a certification, and a green badge does not mean the agent is safe. A red badge means a check failed on your traces; fix the failure and scan again, or keep the fixed badge until you do.

The fixed badge (the second snippet) says only that your project runs agentest, so it reads the same whatever the result. Use it when you run agentest in CI. Say what you run next to it, for example: "CI runs `agentest scan traces/*.otlp.jsonl --strict` on every pull request."

## Keep the badge current in CI

```yaml
name: agentest
on: [push, pull_request]
permissions:
  contents: read
jobs:
  agentest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install agentest-ai
      - run: agentest scan traces/*.otlp.jsonl --strict
```

For a live badge that follows your latest run without committing a file, `agentest std run ... --shields-out` writes a shields.io endpoint file; see ["Tested with agentest" badge](TESTED-WITH-AGENTEST.md#a-live-badge-from-your-own-run).

## Availability

`agentest scan` is on `main` and will be in the next patch release of `agentest-ai`. Until then the fixed badge works today, and `agentest std run --otlp traces.otlp.jsonl --badge-out agentest-badge.svg` is the same run from a clone.

Using the badge? Tell us in [Discussions](https://github.com/srpadmanabhuni/agentest/discussions). Questions and fixes are welcome as issues and pull requests; see [CONTRIBUTING](../CONTRIBUTING.md).
