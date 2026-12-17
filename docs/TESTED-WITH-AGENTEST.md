# "Tested with agentest" badge

If you check your agent's traces with agentest, you can add this badge to your README:

[![tested with agentest](https://img.shields.io/badge/tested%20with-agentest-2ea44f)](https://github.com/srpadmanabhuni/agentest)

Want a badge written from your own run with one command? See [Add a "tested with agentest" badge](BADGE.md).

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

## Show your own result

The badge above is a fixed image, so it says "tested with agentest" whether or not your project passes. A badge written from your own run shows your result instead. `--badge-out` and `--shields-out` ship on main today and will be in the next patch release of `agentest-ai`. Add `--badge-out` to your `std run`:

```bash
agentest std run --otlp trace.otlp.json --badge-out agentest-badge.svg
```

The SVG is small and self-contained (no shields.io request): the left side always says `agentest`, the right side says your result — `0 fail` on green when every measured check passes, `2 fail` on red with the number of failed checks, or `no run` on grey when nothing was measured. It is a pure function of the verdicts, so the same run always writes the same bytes. Commit the file next to your README and embed it:

```md
![agentest](agentest-badge.svg)
```

## Share your result

Add `--card-out` to save a 1200 × 630 SVG alongside the usual run output. Try it on a reference agent from a clone.

```bash
agentest std run --agent a22 --card-out card.svg
```

The card shows pass, fail and n/a counts and up to three failed checks with shortened details. For multiple agents, it totals the verdicts and names the agent on each failure. The file uses system fonts and needs no external assets. Review agent names and failure details for sensitive information before sharing. The existing `--card` option still reads an A2A AgentCard.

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

## A live badge from your own run

`agentest std run ... --shields-out agentest-badge.json` also writes a [shields.io endpoint](https://shields.io/badges/endpoint-badge) file, for example `{"schemaVersion": 1, "label": "agentest", "message": "0 fail", "color": "brightgreen"}`. The colour is `red` when a check failed, `lightgrey` with `no run` when nothing was measured, and `brightgreen` with `0 fail` otherwise, the same wording as the SVG badge. Publish the file from CI (for example to a branch or GitHub Pages), then point the badge at its raw URL, URL-encoded:

```text
https://img.shields.io/endpoint?url=<encoded raw URL of the JSON>
```

See [Live badge from CI](developers/CI.md#live-badge-from-ci) for a copy-paste GitHub Actions workflow that writes and publishes this JSON.

Using the badge? Tell us in [Discussions](https://github.com/srpadmanabhuni/agentest/discussions).
