---
title: "How to test a LangChain or LangGraph agent"
description: How to test a LangChain or LangGraph agent offline with agentest: import the recorded message list and check the tool calls.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/how-to-test-a-langchain-agent/#article",
      "headline": "How to test a LangChain or LangGraph agent",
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
          "name": "Which import dialect reads a LangChain or LangGraph message list?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Use agentest std import with --dialect langgraph_msgs on the recorded run saved in the LangChain / LangGraph {role, content, tool_calls} shape."
          }
        },
        {
          "@type": "Question",
          "name": "Do I need to import anything if my LangGraph agent emits OpenTelemetry spans?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "No. If your agent already emits OpenTelemetry GenAI spans, skip the import and run agentest std run --otlp on your trace file."
          }
        },
        {
          "@type": "Question",
          "name": "Can I try this without installing LangGraph?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Yes. The bundled LangGraph sample a15, a plan-and-execute travel planner, ships inside agentest-ai and gives a first verdict with no clone and no framework install."
          }
        }
      ]
    }
  ]
}
</script>

# How to test a LangChain or LangGraph agent

To test a LangChain or LangGraph agent, record the agent's run, convert the recorded message list with the built-in langgraph_msgs import dialect, and judge the resulting trace with agentest. If the agent already emits OpenTelemetry GenAI spans, judge that trace directly. The bundled LangGraph sample a15 gives a first verdict with no clone.

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

## Install

```bash
pip install agentest-ai
```

## Start with the bundled LangGraph sample

```bash
agentest std run --agent a15 --ids T1-001 --format md
```

`a15` is a LangGraph plan-and-execute travel planner that ships inside the package. On agentest-ai 3.12.0, `T1-001` fails with `case0: evaluation: fail`.

## Judge your own recorded run

Save the run's messages in the LangChain / LangGraph `{role, content, tool_calls}` shape, one JSON object per run, then import and judge them. From a clone, the LangGraph quickstart folder has a recorded run:

```bash
agentest std import examples/integrations/langgraph/recorded_run.jsonl --dialect langgraph_msgs --tools examples/frameworks/shared/tools.json --service refund_desk --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card examples/frameworks/shared/agent-card.json --tools examples/frameworks/shared/tools.json --ids T2-001,T2-013 --format md
```

On agentest-ai 3.12.0 both checks pass on this recorded run, because `lookup_order` ran before `issue_refund`.

If your agent already emits OpenTelemetry GenAI spans, skip the import and run `agentest std run --otlp your-trace.otlp.json`.

## FAQ

### Which import dialect reads a LangChain or LangGraph message list?

Use agentest std import with --dialect langgraph_msgs on the recorded run saved in the LangChain / LangGraph {role, content, tool_calls} shape.

### Do I need to import anything if my LangGraph agent emits OpenTelemetry spans?

No. If your agent already emits OpenTelemetry GenAI spans, skip the import and run agentest std run --otlp on your trace file.

### Can I try this without installing LangGraph?

Yes. The bundled LangGraph sample a15, a plan-and-execute travel planner, ships inside agentest-ai and gives a first verdict with no clone and no framework install.

## Related questions

- [Questions about testing AI agents](faq.md)
- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to test AI agent tool calls in CI](how-to-test-tool-calls-in-ci.md)
- [How to catch AI agent regressions offline](how-to-catch-agent-regressions-offline.md)
- [How to test a CrewAI agent](how-to-test-a-crewai-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)

## More

- [LangGraph guide](../integrations/langgraph.md)
- [How to test LangGraph agents with OpenTelemetry and agentest](https://srpadmanabhuni.github.io/agentest/how-to/langgraph.html)
- [Questions about testing AI agents](faq.md)

