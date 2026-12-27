---
description: How to test AI agent tool calls in CI with agentest. Judge recorded traces on every pull request and fail the job when a check fails.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-tool-calls-in-ci/#article",
      "headline": "How do I test tool calls in CI?",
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
          "name": "How do I test tool calls in CI?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Commit the OpenTelemetry traces your agent recorded and run agentest std run with --strict, which exits 1 when any check fails. The agentest GitHub Action wraps the same command for pull requests, and pytest can run the checks too."
          }
        }
      ]
    }
  ]
}
</script>

# How do I test tool calls in CI?

**Run agentest over the OpenTelemetry traces your agent recorded, with `--strict`, so the job exits 1 when any check fails.**
**The agentest GitHub Action wraps the same command for pull requests, and the pytest plugin runs the checks from your test suite.**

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

## More

- [Gate a pull request](../cookbook/gate-a-pull-request.md)
- [GitHub Action and pre-commit hook](../developers/GITHUB-ACTION.md)
- [Questions about testing AI agents](faq.md)
