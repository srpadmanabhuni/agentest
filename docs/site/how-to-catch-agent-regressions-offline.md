---
description: How to catch AI agent regressions offline with agentest. Keep the checks that pass on fixed traces and run them with --strict in CI.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-catch-agent-regressions-offline/#article",
      "headline": "How do I catch agent regressions offline?",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-catch-agent-regressions-offline/",
      "description": "Catch AI agent regressions offline with agentest regression suites.",
      "about": {
        "@type": "SoftwareApplication",
        "name": "agentest",
        "alternateName": "agentest-ai",
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Linux, macOS, Windows",
        "description": "agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.",
        "url": "https://srpadmanabhuni.github.io/agentest/",
        "codeRepository": "https://github.com/srpadmanabhuni/agentest",
        "installUrl": "https://pypi.org/project/agentest-ai/",
        "offers": {
          "@type": "Offer",
          "price": "0",
          "priceCurrency": "USD"
        }
      }
    },
    {
      "@type": "FAQPage",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-catch-agent-regressions-offline/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-catch-agent-regressions-offline/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I catch agent regressions offline?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Keep the recorded traces of failures you fixed, list the check IDs that now pass on them, and run agentest std run with those IDs and --strict in CI. A later change that brings the failure back makes the check fail and the job exit 1, with no model call."
          }
        }
      ]
    }
  ]
}
</script>

# How do I catch agent regressions offline?

**Keep the recorded trace of each failure you fixed, and run the checks that now pass on it with `--strict`.**
**If a later change brings the failure back, the check fails and the CI job exits 1. The checks are fixed rules, so no model is called.**

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## A regression run on the bundled refill sample

From a clone of the repository, the fixed build passes its regression checks:

```bash
agentest std run --agents examples/agnostic_demo/agents --agent refill_bot --ids T1-018,T2-001 --strict
```

On agentest-ai 3.10.2 this prints `refill_bot: 2 pass, 0 fail` and exits 0. Point the same command at the buggy build, `refill_bot_buggy`, and `T1-018` fails and the command exits 1.

## The same idea from pytest

```python
import pytest

@pytest.mark.agentest(trace="traces/fixed_run.otlp.jsonl", checks=["T1-018", "T2-001"])
def test_fixed_run_stays_fixed():
    pass
```

## Compare two saved runs

Save `agentest std run --json` output before and after a change, then compare them. `--fail-on-new-fail` exits 1 when a check that passed before now fails:

```bash
agentest std diff old.json new.json --fail-on-new-fail
```

## More

- [Capability suites and regression suites](../guides/CAPABILITY-AND-REGRESSION-SUITES.md)
- [Regression suite example](https://github.com/srpadmanabhuni/agentest/tree/main/examples/regression_suite)
- [Questions about testing AI agents](faq.md)
