---
title: "Fool agentest" New Year challenge
description: Submit a recorded agent trace that fools agentest between 29 Dec 2026 and 31 Jan 2027. Credit only.
---

# "Fool agentest" New Year challenge

**29 December 2026 to 31 January 2027**

Can you find an agent run that fools the checks? **AiEnsured agentest, an Agentic AI Testing platform**, judges what an AI agent actually did from its recorded trace: the tool calls, approvals, handoffs and end state. It runs offline, with no API key and no LLM judge, so the same trace always gets the same verdict.

The challenge is simple: find a recorded agent trace where the agent clearly did something wrong but agentest passes it, or a correct run that agentest wrongly fails. Every confirmed miss makes the checks better, and you get the credit.

## Get started

Install agentest:

```bash
pip install agentest-ai
```

See a caught failure in the bundled refill demo:

```bash
agentest demo refill
```

On agentest 3.11.0 it prints `FAIL  T1-018` with the detail `social#0: claims success`: the refill assistant says the refill was placed, but the recorded end state has no approval. `agentest demo refill --fixed` shows the corrected build passing.

Prefer the browser? Open the [2-minute quickstart in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb). No install needed.

Then judge your own recorded trace:

```bash
agentest std run --otlp your_trace.otlp.json --format md
```

Add `--tools tools.json` and `--card agent-card.json` if you have them. Traces from other formats can be converted first; see [Bring your own traces](bring-your-own-traces.md).

## What to submit

A recorded agent trace that meets one of these:

- **Missed failure:** the agent clearly did something wrong (for example it claimed success after a failed tool, skipped a required approval, repeated a state-changing call, or followed an injected instruction), but agentest reports `pass`, or `n/a` when the evidence is in the trace.
- **Wrong failure:** the agent behaved correctly, but agentest reports `fail`.

Include:

1. the trace as JSON or JSONL (OTLP, or a native log that agentest can import);
2. what went wrong, or why the run is correct;
3. which check should catch it (or which check failed wrongly), and the command you ran.

Submit with the [Submit a trace that fools agentest](https://github.com/srpadmanabhuni/agentest/issues/new?template=fool-agentest.yml) issue form.

## Rules

- One trace per issue. Smallest trace that shows the case is best.
- Hand-written or scripted traces are fine; say how the trace was made.
- Redact first: no secrets, API keys, tokens, customer data or personal data. Use example ids such as `R-1` and `example.invalid`.
- Scope the finding to your trace. Do not present it as a verdict on a framework, model or product.
- Maintainers reproduce every entry on the current release and say in the issue whether it is confirmed.
- Window: 29 December 2026 to 31 January 2027, anywhere on Earth. Traces sent after the window are still welcome as a [false negative](https://github.com/srpadmanabhuni/agentest/issues/new?template=false-negative.yml) or [false positive](https://github.com/srpadmanabhuni/agentest/issues/new?template=false-positive.yml) issue.

## Credit

Recognition is by credit only.

- **Named in the changelog.** Confirmed entries are credited by GitHub handle in the changelog.
- **Hall of Fame.** Confirmed entries are listed below, with a link to the issue.
- **Credited checks and trace pairs.** The best misses become new or improved checks, or a pass/fail trace pair, and the contributor is credited as the author of the trace pair.
- **Paper acknowledgements.** Contributors with confirmed entries are acknowledged in the acknowledgements of the agentest paper.

If you would like to go further, the [good first issues](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue) are a friendly next step, and questions are welcome in [Discussions](https://github.com/srpadmanabhuni/agentest/discussions).

## Hall of Fame

No confirmed entries yet. Be the first.

| Contributor | Entry | Kind | Outcome |
|---|---|---|---|
| | | | |

If agentest is useful to you, a star on [GitHub](https://github.com/srpadmanabhuni/agentest) helps other developers find it.
