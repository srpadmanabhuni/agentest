---
title: "How to test a CrewAI agent"
description: How to test a CrewAI agent offline with agentest: judge the crew's recorded trace or imported task log.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-crewai-agent/#article",
      "headline": "How to test a CrewAI agent",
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
          "name": "Which import dialect reads a CrewAI task log?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Use agentest std import with --dialect crewai on the recorded run in the crew's own shape, then judge the output trace with agentest std run."
          }
        },
        {
          "@type": "Question",
          "name": "Do I need to import anything if my crew exports OpenTelemetry spans?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "No. If your crew already exports OpenTelemetry GenAI spans, skip the import and run agentest std run --otlp on your trace file."
          }
        },
        {
          "@type": "Question",
          "name": "Can I try this without installing CrewAI?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Yes. The bundled CrewAI sample a65, a researcher and editor crew, ships inside agentest-ai and gives a first verdict with no clone and no CrewAI install."
          }
        }
      ]
    }
  ]
}
</script>

# How to test a CrewAI agent

To test a CrewAI agent, record the crew's run and judge its trace with agentest. Export OpenTelemetry GenAI spans from the crew, or import the recorded task log with the built-in crewai import dialect, then run the checks. The bundled CrewAI sample a65 gives a first verdict with no clone and no CrewAI install.

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## Start with the bundled CrewAI sample

```bash
agentest std run --agent a65 --ids T1-001 --format md
```

`a65` is a CrewAI researcher and editor crew that ships inside the package. On agentest-ai 3.12.0, `T1-001` fails.

## Judge your own recorded run

From a clone, the CrewAI quickstart folder has a recorded run in the crew's own shape:

```bash
agentest std import examples/integrations/crewai/recorded_run.jsonl --dialect crewai --tools examples/frameworks/shared/tools.json --service refund_desk --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card examples/frameworks/shared/agent-card.json --tools examples/frameworks/shared/tools.json --format md
```

If your crew already exports OpenTelemetry GenAI spans, skip the import and run `agentest std run --otlp your-trace.otlp.json`.

## FAQ

### Which import dialect reads a CrewAI task log?

Use agentest std import with --dialect crewai on the recorded run in the crew's own shape, then judge the output trace with agentest std run.

### Do I need to import anything if my crew exports OpenTelemetry spans?

No. If your crew already exports OpenTelemetry GenAI spans, skip the import and run agentest std run --otlp on your trace file.

### Can I try this without installing CrewAI?

Yes. The bundled CrewAI sample a65, a researcher and editor crew, ships inside agentest-ai and gives a first verdict with no clone and no CrewAI install.

## Related questions

- [Questions about testing AI agents](faq.md)
- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to test AI agent tool calls in CI](how-to-test-tool-calls-in-ci.md)
- [How to catch AI agent regressions offline](how-to-catch-agent-regressions-offline.md)
- [How to test a LangChain or LangGraph agent](how-to-test-a-langchain-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)

## More

- [CrewAI guide](../integrations/crewai.md)
- [How to test CrewAI agents with OpenTelemetry and agentest](https://srpadmanabhuni.github.io/agentest/how-to/crewai.html)
- [Questions about testing AI agents](faq.md)

