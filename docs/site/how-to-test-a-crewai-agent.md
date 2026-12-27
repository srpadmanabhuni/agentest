---
description: How to test a CrewAI agent offline with agentest: judge the crew's recorded trace or imported task log.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-crewai-agent/#article",
      "headline": "How do I test a CrewAI agent?",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-crewai-agent/",
      "description": "How to test a CrewAI agent offline with agentest: judge the crew's recorded trace or imported task log.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-crewai-agent/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-crewai-agent/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I test a CrewAI agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Record the crew's run and judge its trace with agentest: export OpenTelemetry GenAI spans, or import the recorded task log with the built-in crewai import dialect. A bundled CrewAI sample, a65, gives a first verdict with no clone and no CrewAI install."
          }
        }
      ]
    }
  ]
}
</script>

# How do I test a CrewAI agent?

**Record the crew's run and judge its trace with agentest: export OpenTelemetry GenAI spans, or import the recorded task log with the built-in crewai import dialect.**
**A bundled CrewAI sample, a65, gives a first verdict with no clone and no CrewAI install.**

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## Start with the bundled CrewAI sample

```bash
agentest std run --agent a65 --ids T1-001 --format md
```

`a65` is a CrewAI researcher and editor crew that ships inside the package. On agentest-ai 3.10.2, `T1-001` fails.

## Judge your own recorded run

From a clone, the CrewAI quickstart folder has a recorded run in the crew's own shape:

```bash
agentest std import examples/integrations/crewai/recorded_run.jsonl --dialect crewai --tools examples/frameworks/shared/tools.json --service refund_desk --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card examples/frameworks/shared/agent-card.json --tools examples/frameworks/shared/tools.json --format md
```

If your crew already exports OpenTelemetry GenAI spans, skip the import and run `agentest std run --otlp your-trace.otlp.json`.

## More

- [CrewAI guide](../integrations/crewai.md)
- [How to test CrewAI agents with OpenTelemetry and agentest](https://srpadmanabhuni.github.io/agentest/how-to/crewai.html)
- [Questions about testing AI agents](faq.md)

