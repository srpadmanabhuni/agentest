# "Tested with agentest" badge

If you check your agent's traces with agentest, you can add this badge to your README:

[![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)

## Copy the snippet

Markdown:

```markdown
[![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)
```

HTML:

```html
<a href="https://github.com/srpadmanabhuni/agentest"><img alt="tested with agentest" src="https://img.shields.io/badge/tested%20with-agentest-2ea44f"></a>
```

reStructuredText:

```rst
.. image:: https://img.shields.io/badge/tested%20with-agentest-2ea44f
   :target: https://github.com/srpadmanabhuni/agentest
   :alt: tested with agentest
```

## What the badge means

It means your project runs agentest on its agent traces, ideally in CI. It does not mean certification, and it does not mean every check passes. If you want a line to go with it, you could say what you run, for example: "CI runs `agentest std run --otlp traces/*.jsonl` on every pull request."

## Add agentest to your project

Install from PyPI:

```bash
pip install agentest-ai
```

Then, from a clone, run it on the sample trace that ships in the repository:

```bash
agentest std run --otlp examples/first_trace/trace.otlp.json --tools examples/first_trace/tools.json --format md
```

Swap in your own trace file.

To run it in CI, use the GitHub Action [srpadmanabhuni/agentest-action](https://github.com/srpadmanabhuni/agentest-action) or follow [GitHub Action](developers/GITHUB-ACTION.md).

## Add the badge once agentest runs in CI

Once a workflow in your repository installs agentest and runs it on recorded traces, paste the snippet above into your README.

Install from PyPI first:

```bash
pip install agentest-ai
```

A minimal GitHub Actions workflow that does the same, then runs the checks:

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
      - name: Install agentest
        run: pip install agentest-ai
      - name: Run agentest
        run: agentest std run --otlp traces/*.otlp.jsonl --format md --strict
```

The job fails when any check returns `fail`. Adjust the `--otlp` path to your traces.

## Generated badge from a run (in progress)

[Pull request #600](https://github.com/srpadmanabhuni/agentest/pull/600) (by mir-ashiq) proposes writing an SVG badge from a run (`--badge-out`). That work is in progress. You can use the shields.io snippet on this page without it.

Using the badge? Tell us in [Discussions](https://github.com/srpadmanabhuni/agentest/discussions).
