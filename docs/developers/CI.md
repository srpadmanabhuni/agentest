# CI integration

agentest runs offline, needs no secrets and costs nothing. Record traces in your pipeline (or commit them), then:

**Shortest path:** the composite GitHub Action (`uses: srpadmanabhuni/agentest@<sha>`) and the pre-commit hooks in [GITHUB-ACTION.md](GITHUB-ACTION.md). The workflows below do the same with plain `pip` and `agentest` steps.

## Minimal gate

Save this as `.github/workflows/agentest.yml`; replace `my_agent` with your agent folder under `agents/`, containing `agent-card.json`, `tools.json`, and recorded traces in `traces/`.

```yaml
name: agent-gate
on: [push, pull_request]
permissions: {contents: read}
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12"}
      - run: python -m pip install agentest-ai
      - run: agentest std run --agents agents --agent my_agent --mode strict --strict
```

`--strict` returns exit code 1 when any check fails, making the step and job fail; it returns 0 when no check fails (which may include `n/a` verdicts).

`n/a` means the trace had no evidence for a check, so a thin trace or a changed trace format can turn many checks into `n/a` while the build stays green. Add `--max-na N` to also exit with code 1 when more than `N` checks that apply to the run are `n/a` (the count is printed to stderr). A check marked `applies: false` in the verdicts (it does not fit the trace kind, or it needs a test input the run did not include; see [TRACE-KINDS.md](../TRACE-KINDS.md)) is not counted, so the gate measures the same thing as `na_rate.applicable`. The stderr line gives both numbers and, for the n/a checks that apply, what they are waiting for (a declaration, related test inputs, framework support, or a signal the trace lacks; `na_cause` in [INTEROP.md](../INTEROP.md#optional-members-added-within-1)). Without it, behaviour is unchanged. For example, `agentest std run ... --strict --max-na 20` fails the job on any fail or when coverage drops below your baseline.
For saved reports and a run summary, use the [full gate workflow](../../examples/integrations/github-actions-gate.yml) and [tutorial 4](../tutorials/04-ci-cd-github-actions.md).

## SARIF and JUnit reports

```yaml
# .github/workflows/agentest.yml
name: agent assurance
on: [push, pull_request]
jobs:
  agentest:
    runs-on: ubuntu-latest
    permissions: {contents: read, security-events: write}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12"}
      - run: pip install agentest-ai
      # 1. produce traces: run your agent's test inputs with OTel export to a file (see INSTRUMENTING.md)
      - run: python run_agent_tests.py --otlp-out traces.jsonl
      # 2. judge them
      - run: agentest std run --otlp traces.jsonl --card agent-card.json --tools tools.json --mode strict --format sarif --out agentest.sarif
      - run: agentest std run --otlp traces.jsonl --card agent-card.json --tools tools.json --mode strict --format junit --out agentest.xml --strict
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with: {sarif_file: agentest.sarif}
```

- `--strict` makes the job fail on any fail verdict. To gate on P0 only, disable the rest in a config file
  (`disable: [...]`) or join the versioned JSON `results[]` with `agentest std catalog --format csv` (column `priority`).
- JUnit output works with any CI that reads JUnit (GitLab, Jenkins, Azure DevOps, CircleCI).
- SARIF works with any SARIF viewer; uploading to GitHub code scanning is optional.

## The repository's own CI

`.github/workflows/ci.yml` runs ruff, `pytest` (including the agent-independence, no-lock-in and doc-link tests),
the catalogue pin check, the regression floors and a fresh install.
