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

## Show your own result

The badge above is a fixed image, so it says "tested with agentest" whether or not your project passes. A badge written from your own run shows your result instead. Add `--badge-out` to your `std run`:

```bash
agentest std run --otlp trace.otlp.json --badge-out agentest-badge.svg
```

The SVG is small and self-contained (no shields.io request): the left side always says `agentest`, the right side says your result — `0 fail` on green when every measured check passes, `2 fail` on red with the number of failed checks, or `no run` on grey when nothing was measured. It is a pure function of the verdicts, so the same run always writes the same bytes. Commit the file next to your README and embed it:

```md
![agentest](agentest-badge.svg)
```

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

## A live badge from your own run

`agentest std run ... --shields-out agentest-badge.json` also writes a [shields.io endpoint](https://shields.io/badges/endpoint-badge) file, for example `{"schemaVersion": 1, "label": "agentest", "message": "0 fail", "color": "brightgreen"}`. The colour is `red` when a check failed, `lightgrey` with `no run` when nothing was measured, and `brightgreen` with `0 fail` otherwise, the same wording as the SVG badge. Publish the file from CI (for example to a branch or GitHub Pages), then point the badge at its raw URL, URL-encoded:

```text
https://img.shields.io/endpoint?url=<encoded raw URL of the JSON>
```

Using the badge? Tell us in [Discussions](https://github.com/srpadmanabhuni/agentest/discussions).
