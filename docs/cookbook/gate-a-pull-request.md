# Gate a pull request in GitHub Actions

**Problem.** A prompt or tool change makes the agent claim success after a failed step, and nothing in the pull request notices.

## Set it up

Commit the traces your agent recorded on its regression cases, for example under `traces/`, and add `.github/workflows/agentest.yml`:

```yaml
name: agentest
on: [pull_request]
jobs:
  agent-traces:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          otlp: traces/*.otlp.jsonl
```

Without the Action, the same gate is two commands:

```yaml
      - run: pip install agentest-ai
      - run: agentest std run --otlp traces/*.otlp.jsonl --strict
```

`--strict` exits 1 when any check fails, so the pull request check fails. To gate from pytest instead, see the [pytest and CI notebook](../../notebooks/pytest_ci.ipynb).

## Run it locally

See both outcomes on the bundled refill sample:

```bash
pip install agentest-ai
agentest demo refill --no-color; echo "exit code: $?"
agentest demo refill --fixed --no-color; echo "exit code: $?"
```

## Expected output

```text
    FAIL  T1-018  API success flag matches terminal oracle
          social#0: claims success
exit code: 1

    PASS  T1-018  API success flag matches terminal oracle
          claims consistent over 8 run(s)
exit code: 0
```

Guides: [CI](../developers/CI.md), [GitHub Action](../developers/GITHUB-ACTION.md).
