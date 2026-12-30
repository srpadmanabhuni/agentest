---
title: "How to catch AI agent regressions offline"
description: How to catch AI agent regressions offline with agentest. Keep the checks that pass on fixed traces and run them with --strict in CI.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-catch-agent-regressions-offline/#article",
      "headline": "How to catch AI agent regressions offline",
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
          "name": "Which traces should an agent regression suite keep?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Keep the recorded trace of each failure you fixed, and note the check IDs that now pass on it. Run those IDs with --strict so a returning failure fails the job."
          }
        },
        {
          "@type": "Question",
          "name": "How can I see a regression on the bundled sample?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "From a clone, run agentest std run on the fixed refill_bot with --ids T1-018,T2-001 --strict, which passes. Point the same command at refill_bot_buggy, and T1-018 fails and the command exits 1."
          }
        },
        {
          "@type": "Question",
          "name": "Can pytest keep a fixed agent run fixed?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Yes. Mark a test with @pytest.mark.agentest, naming the fixed trace and the checks that must keep passing. If a later change breaks one of them, the test fails."
          }
        },
        {
          "@type": "Question",
          "name": "How do I compare two saved agentest runs?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Save the agentest std run --json output before and after a change, then run agentest std diff old.json new.json --fail-on-new-fail. It exits 1 when a check that passed before now fails."
          }
        }
      ]
    }
  ]
}
</script>

# How to catch AI agent regressions offline

To catch AI agent regressions offline, keep the recorded trace of each failure you fixed and run the checks that now pass on it with --strict in CI. If a later change brings the failure back, the check fails and the job exits 1. Compare saved JSON results before and after a change with agentest std diff --fail-on-new-fail.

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

On agentest-ai 3.11.0 this prints `refill_bot: 2 pass, 0 fail` and exits 0. Point the same command at the buggy build, `refill_bot_buggy`, and `T1-018` fails and the command exits 1.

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

## FAQ

### Which traces should an agent regression suite keep?

Keep the recorded trace of each failure you fixed, and note the check IDs that now pass on it. Run those IDs with --strict so a returning failure fails the job.

### How can I see a regression on the bundled sample?

From a clone, run agentest std run on the fixed refill_bot with --ids T1-018,T2-001 --strict, which passes. Point the same command at refill_bot_buggy, and T1-018 fails and the command exits 1.

### Can pytest keep a fixed agent run fixed?

Yes. Mark a test with @pytest.mark.agentest, naming the fixed trace and the checks that must keep passing. If a later change breaks one of them, the test fails.

### How do I compare two saved agentest runs?

Save the agentest std run --json output before and after a change, then run agentest std diff old.json new.json --fail-on-new-fail. It exits 1 when a check that passed before now fails.

## Related questions

- [Questions about testing AI agents](faq.md)
- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to test AI agent tool calls in CI](how-to-test-tool-calls-in-ci.md)
- [How to test a LangChain or LangGraph agent](how-to-test-a-langchain-agent.md)
- [How to test a CrewAI agent](how-to-test-a-crewai-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)

## More

- [Capability suites and regression suites](../guides/CAPABILITY-AND-REGRESSION-SUITES.md)
- [Regression suite example](https://github.com/srpadmanabhuni/agentest/tree/main/examples/regression_suite)
- [Questions about testing AI agents](faq.md)
