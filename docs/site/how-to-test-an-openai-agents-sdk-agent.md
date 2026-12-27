---
description: How to test an OpenAI Agents SDK agent offline with agentest: judge the recorded trace or imported run items.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-openai-agents-sdk-agent/#article",
      "headline": "How do I test an OpenAI Agents SDK agent?",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-openai-agents-sdk-agent/",
      "description": "How to test an OpenAI Agents SDK agent offline with agentest: judge the recorded trace or imported run items.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-openai-agents-sdk-agent/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-an-openai-agents-sdk-agent/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I test an OpenAI Agents SDK agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Record the run and judge its trace with agentest: emit OpenTelemetry GenAI spans, or import the recorded run items with the built-in openai_agents import dialect. A bundled OpenAI Agents SDK sample, a22, gives a first verdict with no clone and no SDK install."
          }
        }
      ]
    }
  ]
}
</script>

# How do I test an OpenAI Agents SDK agent?

**Record the run and judge its trace with agentest: emit OpenTelemetry GenAI spans, or import the recorded run items with the built-in openai_agents import dialect.**
**A bundled OpenAI Agents SDK sample, a22, gives a first verdict with no clone and no SDK install.**

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## Start with the bundled OpenAI Agents SDK sample

```bash
agentest std run --agent a22 --ids T1-018 --format md
```

`a22` is an OpenAI Agents SDK shopping agent that ships inside the package. On agentest-ai 3.10.2, `T1-018` fails.

## Judge your own recorded run

From a clone, the OpenAI Agents SDK quickstart folder has a recorded run:

```bash
agentest std import examples/integrations/openai_agents/recorded_run.jsonl --dialect openai_agents --tools examples/frameworks/shared/tools.json --service refund_desk --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card examples/frameworks/shared/agent-card.json --tools examples/frameworks/shared/tools.json --ids T2-001,T2-013 --format md
```

On agentest-ai 3.10.2 both checks pass on this recorded run, because `lookup_order` ran before `issue_refund`.

## More

- [OpenAI Agents SDK guide](../integrations/openai-agents-sdk.md)
- [How to test OpenAI Agents SDK agents with OpenTelemetry and agentest](https://srpadmanabhuni.github.io/agentest/how-to/openai-agents-sdk.html)
- [Questions about testing AI agents](faq.md)

