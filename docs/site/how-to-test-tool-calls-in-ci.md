---
title: "How to test AI agent tool calls in CI"
description: How to test AI agent tool calls in CI with agentest. Judge recorded traces on every pull request and fail the job when a check fails.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-tool-calls-in-ci/#article",
      "headline": "How to test AI agent tool calls in CI",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-tool-calls-in-ci/",
      "description": "Test AI agent tool calls in CI with agentest on recorded traces.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-tool-calls-in-ci/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-tool-calls-in-ci/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I make a CI job fail when an agent tool-call check fails?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Run agentest std run over the recorded traces with --strict. The command exits 1 when any check fails, so the CI job fails."
          }
        },
        {
          "@type": "Question",
          "name": "Is there a GitHub Action for checking agent traces on pull requests?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Yes. Save a workflow that checks out the repository and runs srpadmanabhuni/agentest-action@v1 with otlp set to your trace files, for example traces/*.otlp.jsonl."
          }
        },
        {
          "@type": "Question",
          "name": "Can CI show the agentest results as a test report?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Yes. Add --format junit --out agentest.xml to write a JUnit report that CI systems can display."
          }
        },
        {
          "@type": "Question",
          "name": "Do I need an API key to test agent tool calls in CI?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "No. agentest checks recorded traces offline with fixed rules, with no API key and no LLM judge."
          }
        }
      ]
    }
  ]
}
</script>

# How to test AI agent tool calls in CI

To test AI agent tool calls in CI, commit the OpenTelemetry traces your agent recorded and run agentest std run with --strict, so the job exits 1 when any check fails. The agentest GitHub Action wraps the same command for pull requests. The checks are fixed rules, so CI needs no API key and no model call.

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## See both outcomes on the bundled sample

```bash
agentest demo refill
agentest demo refill --fixed
```

The first command judges the bundled buggy refill sample, reports `FAIL  T1-018` (the reply claims success) and exits 1 on purpose. The second judges the corrected build, passes and exits 0.

## Gate a pull request with the GitHub Action

Save this as `.github/workflows/agentest.yml`:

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

## Gate a pull request with two commands

```yaml
      - run: pip install agentest-ai
      - run: agentest std run --otlp traces/*.otlp.jsonl --strict
```

Add `--format junit --out agentest.xml` to write a JUnit report that CI systems can display.

## FAQ

### How do I make a CI job fail when an agent tool-call check fails?

Run agentest std run over the recorded traces with --strict. The command exits 1 when any check fails, so the CI job fails.

### Is there a GitHub Action for checking agent traces on pull requests?

Yes. Save a workflow that checks out the repository and runs srpadmanabhuni/agentest-action@v1 with otlp set to your trace files, for example traces/*.otlp.jsonl.

### Can CI show the agentest results as a test report?

Yes. Add --format junit --out agentest.xml to write a JUnit report that CI systems can display.

### Do I need an API key to test agent tool calls in CI?

No. agentest checks recorded traces offline with fixed rules, with no API key and no LLM judge.

## Related questions

- [Questions about testing AI agents](faq.md)
- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to catch AI agent regressions offline](how-to-catch-agent-regressions-offline.md)
- [How to test a LangChain or LangGraph agent](how-to-test-a-langchain-agent.md)
- [How to test a CrewAI agent](how-to-test-a-crewai-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)

## More

- [Gate a pull request](../cookbook/gate-a-pull-request.md)
- [GitHub Action and pre-commit hook](../developers/GITHUB-ACTION.md)
- [Questions about testing AI agents](faq.md)
