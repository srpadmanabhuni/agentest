---
description: How to test a LangChain or LangGraph agent offline with agentest: import the recorded message list and check the tool calls.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-langchain-agent/#article",
      "headline": "How do I test a LangChain or LangGraph agent?",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-langchain-agent/",
      "description": "How to test a LangChain or LangGraph agent offline with agentest: import the recorded message list and check the tool calls.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-langchain-agent/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-langchain-agent/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I test a LangChain or LangGraph agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Record the agent's run, convert the LangChain / LangGraph message list with the built-in langgraph_msgs import dialect, and judge the resulting trace with agentest. A bundled LangGraph sample, a15, gives a first verdict with no clone and no framework install."
          }
        }
      ]
    }
  ]
}
</script>

# How do I test a LangChain or LangGraph agent?

**Record the agent's run, convert the LangChain / LangGraph message list with the built-in langgraph_msgs import dialect, and judge the resulting trace with agentest.**
**A bundled LangGraph sample, a15, gives a first verdict with no clone and no framework install.**

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## Start with the bundled LangGraph sample

```bash
agentest std run --agent a15 --ids T1-001 --format md
```

`a15` is a LangGraph plan-and-execute travel planner that ships inside the package. On agentest-ai 3.10.2, `T1-001` fails with `case0: evaluation: fail`.

## Judge your own recorded run

Save the run's messages in the LangChain / LangGraph `{role, content, tool_calls}` shape, one JSON object per run, then import and judge them. From a clone, the LangGraph quickstart folder has a recorded run:

```bash
agentest std import examples/integrations/langgraph/recorded_run.jsonl --dialect langgraph_msgs --tools examples/frameworks/shared/tools.json --service refund_desk --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card examples/frameworks/shared/agent-card.json --tools examples/frameworks/shared/tools.json --ids T2-001,T2-013 --format md
```

On agentest-ai 3.10.2 both checks pass on this recorded run, because `lookup_order` ran before `issue_refund`.

If your agent already emits OpenTelemetry GenAI spans, skip the import and run `agentest std run --otlp your-trace.otlp.json`.

## More

- [LangGraph guide](../integrations/langgraph.md)
- [How to test LangGraph agents with OpenTelemetry and agentest](https://srpadmanabhuni.github.io/agentest/how-to/langgraph.html)
- [Questions about testing AI agents](faq.md)

