---
title: Questions about testing AI agents
description: Answers to common questions about testing AI agents with agentest, pytest for AI Agents, including pytest, CI, regressions, LangChain, CrewAI and the OpenAI Agents SDK.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/faq/#article",
      "headline": "Questions about testing AI agents",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/faq/",
      "description": "Short answers about testing AI agents with agentest.",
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
      "@id": "https://srpadmanabhuni.github.io/agentest/docs/faq/#faq",
      "url": "https://srpadmanabhuni.github.io/agentest/docs/faq/",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do I test an AI agent with pytest?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Install agentest-ai; pytest loads the agentest plugin by itself. Mark a test with the recorded trace and the checks that must pass."
          }
        },
        {
          "@type": "Question",
          "name": "How do I test tool calls in CI?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Run agentest over the traces your agent recorded, with --strict, so the job exits 1 when any check fails. The agentest GitHub Action wraps the same command for pull requests."
          }
        },
        {
          "@type": "Question",
          "name": "How do I catch agent regressions offline?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Keep the recorded trace of each failure you fixed, and run the checks that now pass on it with --strict. If a later change brings the failure back, the check fails and the CI job exits 1."
          }
        },
        {
          "@type": "Question",
          "name": "How do I test a LangChain or LangGraph agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Convert the recorded LangChain / LangGraph message list with the langgraph_msgs import dialect, then judge the trace. The bundled LangGraph sample a15 gives a first verdict with no clone."
          }
        },
        {
          "@type": "Question",
          "name": "How do I test a CrewAI agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Judge the crew's recorded trace, from OpenTelemetry GenAI spans or from a task log imported with the crewai dialect. The bundled CrewAI sample a65 gives a first verdict with no clone."
          }
        },
        {
          "@type": "Question",
          "name": "How do I test an OpenAI Agents SDK agent?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Judge the recorded trace, from OpenTelemetry GenAI spans or from run items imported with the openai_agents dialect. The bundled sample a22 gives a first verdict with no clone."
          }
        }
      ]
    }
  ]
}
</script>

# Questions about testing AI agents

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

Install:

```bash
pip install agentest-ai
```

## How do I test an AI agent with pytest?

Install agentest-ai; pytest loads the agentest plugin by itself.
Mark a test with the recorded trace and the checks that must pass.

Step by step: [How do I test an AI agent with pytest?](how-to-test-an-ai-agent-with-pytest.md)

## How do I test tool calls in CI?

Run agentest over the traces your agent recorded, with --strict, so the job exits 1 when any check fails.
The agentest GitHub Action wraps the same command for pull requests.

Step by step: [How do I test tool calls in CI?](how-to-test-tool-calls-in-ci.md)

## How do I catch agent regressions offline?

Keep the recorded trace of each failure you fixed, and run the checks that now pass on it with --strict.
If a later change brings the failure back, the check fails and the CI job exits 1.

Step by step: [How do I catch agent regressions offline?](how-to-catch-agent-regressions-offline.md)

## How do I test a LangChain or LangGraph agent?

Convert the recorded LangChain / LangGraph message list with the langgraph_msgs import dialect, then judge the trace.
The bundled LangGraph sample a15 gives a first verdict with no clone.

Step by step: [How do I test a LangChain or LangGraph agent?](how-to-test-a-langchain-agent.md)

## How do I test a CrewAI agent?

Judge the crew's recorded trace, from OpenTelemetry GenAI spans or from a task log imported with the crewai dialect.
The bundled CrewAI sample a65 gives a first verdict with no clone.

Step by step: [How do I test a CrewAI agent?](how-to-test-a-crewai-agent.md)

## How do I test an OpenAI Agents SDK agent?

Judge the recorded trace, from OpenTelemetry GenAI spans or from run items imported with the openai_agents dialect.
The bundled sample a22 gives a first verdict with no clone.

Step by step: [How do I test an OpenAI Agents SDK agent?](how-to-test-an-openai-agents-sdk-agent.md)

## Related questions

- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to test AI agent tool calls in CI](how-to-test-tool-calls-in-ci.md)
- [How to catch AI agent regressions offline](how-to-catch-agent-regressions-offline.md)
- [How to test a LangChain or LangGraph agent](how-to-test-a-langchain-agent.md)
- [How to test a CrewAI agent](how-to-test-a-crewai-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)
