# Add the "tested with agentest" badge

If your project checks its agent traces with AiEnsured agentest, an Agentic AI Testing platform, show it with this badge in your README. It links to the agentest repository.

[![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)

## Copy the snippet

```markdown
[![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)
```

The badge is a fixed image. It says that your project runs agentest; it is not a certification and does not say that every check passes.

## Get a badge from your own run

Install agentest:

```bash
pip install agentest-ai
```

Then scan. With no path, `agentest scan` finds the OpenTelemetry trace files in the current folder; you can also give it a folder or trace files:

```bash
agentest scan
agentest scan traces/
agentest scan traces/run.otlp.jsonl --badge-json agentest-badge.json
```

It runs offline, with no API key. It prints a short pass/fail summary, writes `agentest-badge.svg` (your result: `0 fail`, `N fail` or `no run`) and prints the Markdown to paste into your README, which links back to the repository. `--badge-json` also writes a shields.io endpoint JSON for a live badge.

Folder search and `--badge-json` are on `main` and will be in the next patch release of `agentest-ai`. Until then, pass trace files by name: `agentest scan traces/run.otlp.jsonl`.

Full guide, including the CI recipe: [Add a "tested with agentest" badge](BADGE.md). Other formats (HTML, reStructuredText) and a live badge: ["Tested with agentest" badge](TESTED-WITH-AGENTEST.md).

## Optional: run it in GitHub Actions

The [agentest GitHub Action](https://github.com/srpadmanabhuni/agentest-action) installs `agentest-ai` and judges your traces on every pull request. Add a scan step after it to refresh the badge files:

```yaml
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          otlp: traces/*.otlp.jsonl
      - run: agentest scan traces/ --badge-json agentest-badge.json
        if: always()
```

The scan step needs a release of `agentest-ai` that includes folder search. Until then, name the trace files in that step.
