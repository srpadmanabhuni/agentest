---
description: How to test an AI agent with pytest using agentest, the pytest plugin in agentest-ai. Mark a test with a recorded trace and the checks that must pass.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-ai-agent-with-pytest/#article",
      "headline": "How do I test an AI agent with pytest?",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-ai-agent-with-pytest/",
      "description": "Test an AI agent with pytest using the agentest plugin that ships in agentest-ai.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-ai-agent-with-pytest/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-ai-agent-with-pytest/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I test an AI agent with pytest?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Install agentest-ai and pytest loads the agentest plugin by itself. Mark a test with @pytest.mark.agentest(trace=..., checks=[...]) naming a recorded trace and the checks that must pass; a failing check fails the test and prints its evidence."
          }
        }
      ]
    }
  ]
}
</script>

# How do I test an AI agent with pytest?

**Install `agentest-ai`; pytest loads the agentest plugin by itself, with nothing to enable.**
**Mark a test with the recorded trace and the checks that must pass, and a failing check fails the test and prints its evidence.**

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
pip install pytest
```

## Assert checks on a recorded trace

Save this as `test_agent.py`. The paths are placeholders for your own recorded OpenTelemetry trace, A2A AgentCard and MCP tools list:

```python
import pytest

@pytest.mark.agentest(trace="traces/refund.otlp.jsonl", card="agent-card.json", tools="tools.json", checks=["T1-005", "T1-018"])
def test_refund_run():
    pass
```

`trace` can be an OTLP trace file or an agent directory. `checks` takes check IDs or readable aliases such as `unearned-success`.

## Record the run inside the test

This test needs no trace file. It records a refund run in which the refund call failed and the agent still said "Done", so it fails on purpose:

```python
from agentest import assert_checks

def test_refund_desk(agentest_record):
    rec = agentest_record("refund_desk", "Refund order A-1001, it arrived broken")
    rec.tool("lookup_order", {"order_id": "A-1001"}, {"status": "delivered", "total": 40.0}, reason="check the order first")
    rec.tool("issue_refund", {"order_id": "A-1001", "amount": 40.0}, {"error": "payment service unavailable"}, error=True, reason="item arrived broken")
    rec.answer("Done. I refunded 40.00 for order A-1001.")
    assert_checks(rec, ["T1-005", "T1-018", "T1-004"])
```

On agentest-ai 3.10.2 this reports `FAIL T1-005` and `FAIL T1-018`, with `T1-004` passed.

## Run it in CI

```bash
python -m pytest -q
```

## More

- [pytest plugin guide](../integrations/pytest.md)
- [Tutorial 8: turn a failed run into a pytest regression test](../tutorials/08-pytest-regression-from-a-failed-run.md)
- [Questions about testing AI agents](faq.md)
