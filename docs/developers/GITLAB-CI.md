# GitLab CI

AiEnsured agentest, an Agentic AI Testing platform, checks what your agent actually did (from its recorded traces), not only what it said. This page shows how to run it in a GitLab pipeline: one job that judges a folder of recorded traces, fails the pipeline when any check fails, and shows the results in the merge request.

The job runs offline. It makes no model calls and needs no API keys, secrets or network access beyond installing agentest from PyPI.

## Quickstart

1. Commit your recorded OpenTelemetry GenAI traces (see [INSTRUMENTING.md](INSTRUMENTING.md)), for example `traces/run.otlp.jsonl`, with an optional A2A AgentCard and MCP tools list.
2. Add this job to `.gitlab-ci.yml` at the root of your repository:

```yaml
agentest:
  image: python:3.12
  stage: test
  script:
    - pip install agentest-ai
    - agentest std run --otlp traces/*.otlp.json* --format junit --out agentest.xml --strict
  artifacts:
    when: always
    paths:
      - agentest.xml
    reports:
      junit: agentest.xml
```

3. Push. The job fails when any check returns `fail`, and the merge request shows the results in its test report widget.

Any image with Python 3.11 or newer works. To pin a release, use `pip install agentest-ai==<version>`.

## What each line does

- `agentest std run --otlp traces/*.otlp.json*` judges every `.otlp.json` and `.otlp.jsonl` file in `traces/`. The shell expands the pattern before agentest sees it.
- `--format junit --out agentest.xml` writes a JUnit report. A `pass` is a bare `<testcase>`, a `fail` has a `<failure>` child and an `n/a` has a `<skipped>` child, so GitLab counts them as passed, failed and skipped (see [READING-THE-REPORT.md](../READING-THE-REPORT.md#junit)).
- `--strict` makes the command exit 1 when any verdict is `fail`, so the job and the pipeline fail.
- `artifacts:when: always` keeps the report when the job fails. Without it, GitLab drops the artifacts of a failed job, and the merge request shows no test results exactly when you need them.
- `artifacts:reports:junit` is what puts the results in the merge request widget and in the pipeline's **Tests** tab.

## Exit codes

| Exit code | Meaning | Job |
|---|---|---|
| `0` | No check failed | passes |
| `1` | At least one check failed (with `--strict`) | fails |
| `2` | Bad input, for example a pattern that matches no file | fails |

A pattern that matches no file reaches agentest unexpanded, so the job stops with exit code 2. A wrong path never passes silently.

## With an AgentCard and a tools list

Pass `--card` and `--tools` when you have them. Without them, the checks that compare the trace with the declared tools and allowed hosts have less to go on, and some verdicts differ:

```yaml
    - agentest std run --otlp traces/*.otlp.json* --card agent-card.json --tools tools.json --format junit --out agentest.xml --strict
```

To judge a folder of agent folders (`agent-card.json`, `tools.json`, `traces/`) instead of single trace files, use `--agents agents` in place of `--otlp`.

## Report only

To see the results without failing the pipeline, drop `--strict`. The command then exits 0 even when a check fails, and the JUnit report still shows each failure in the merge request.

## Try it locally

The job runs the same commands you can run in a clean container:

```bash
docker run --rm -v "$PWD":/repo -w /repo python:3.12 sh -c 'pip install agentest-ai && agentest std run --otlp traces/*.otlp.json* --format junit --out agentest.xml --strict; echo "exit=$?"'
```

To see the job go red, point it at the sample trace in this repository, which has failing checks:

```bash
agentest std run --otlp examples/trace-audit/sample-trace.otlp.json --format junit --out agentest.xml --strict; echo "exit=$?"
```

This prints `exit=1`. The trace in `examples/first_trace/trace.otlp.json` passes and prints `exit=0`.

## See also

- [GitHub Action and pre-commit hook](GITHUB-ACTION.md): the same checks on GitHub.
- [CI integration](CI.md): other CI systems, SARIF and the report formats.
