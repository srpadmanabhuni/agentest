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
      - run: agentest std run --otlp traces.jsonl --card agent-card.json --tools tools.json --mode strict --profile owasp --format sarif --out agentest.sarif
      - run: agentest std run --otlp traces.jsonl --card agent-card.json --tools tools.json --mode strict --format junit --out agentest.xml --strict
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with: {sarif_file: agentest.sarif}
```

- `--strict` makes the job fail on any fail verdict. To gate on P0 only, disable the rest in a config file
  (`disable: [...]`) or join the versioned JSON `results[]` with `agentest std catalog --format csv` (column `priority`).
- JUnit output works with any CI that reads JUnit (GitLab, Jenkins, Azure DevOps, CircleCI).
- SARIF works with any SARIF viewer; uploading to GitHub code scanning is optional.

## Live badge from CI

Save [examples/integrations/github-actions-badge.yml](../../examples/integrations/github-actions-badge.yml) as `.github/workflows/agentest-badge.yml` and set **Settings → Pages → Source** to **GitHub Actions** (or publish `agentest-badge.json` to a branch and use its raw URL):

```yaml
name: agent-badge

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

env:
  AGENTS_DIR: agents
  AGENT: my_agent
  # --shields-out landed on main (#603); switch to `agentest-ai` once the next patch release ships.
  AGENTEST_REF: main

jobs:
  judge:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install agentest from GitHub
        run: python -m pip install "git+https://github.com/srpadmanabhuni/agentest@${AGENTEST_REF}"
      - name: Judge traces and write shields.io endpoint JSON
        run: |
          mkdir -p badge
          agentest std run --agents "$AGENTS_DIR" --agent "$AGENT" --mode strict \
            --shields-out badge/agentest-badge.json
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v5
        with:
          path: badge

  deploy:
    needs: judge
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Deploy badge to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```

Then add the live badge to your `README.md`, URL-encoding the published JSON URL (for example `https://<owner>.github.io/<repo>/agentest-badge.json`):

```markdown
![agentest](https://img.shields.io/endpoint?url=<encoded raw URL of the JSON>)
```

The badge shows the project's own counts from the latest CI run (`0 fail` on green, `<n> fail` on red, or `no run` on grey) and is not a certification. See [TESTED-WITH-AGENTEST.md](../TESTED-WITH-AGENTEST.md#a-live-badge-from-your-own-run) for the JSON schema and static SVG option.

## The repository's own CI

`.github/workflows/ci.yml` runs ruff, `pytest` (including the agent-independence, no-lock-in and doc-link tests),
the catalogue pin check, the regression floors and a fresh install.
