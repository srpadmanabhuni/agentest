---
description: agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.
---

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "@id": "https://srpadmanabhuni.github.io/agentest/#app",
  "name": "agentest",
  "alternateName": "agentest-ai",
  "applicationCategory": "DeveloperApplication",
  "operatingSystem": "Linux, macOS, Windows",
  "programmingLanguage": "Python",
  "description": "agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.",
  "url": "https://srpadmanabhuni.github.io/agentest/docs/",
  "codeRepository": "https://github.com/srpadmanabhuni/agentest",
  "installUrl": "https://pypi.org/project/agentest-ai/",
  "license": "https://www.apache.org/licenses/LICENSE-2.0",
  "offers": {
    "@type": "Offer",
    "price": "0",
    "priceCurrency": "USD"
  }
}
</script>

# AiEnsured agentest, an Agentic AI Testing platform

agentest is pytest for AI Agents: offline tests of what your agent's tool calls and traces did.

![Terminal recording: pip install agentest-ai, then agentest demo refill reports FAIL T1-018 and exits 1; agentest demo refill --fixed passes the same check and exits 0](../assets/readme-hero.gif)

**Test what your agent did, not what it said.** agentest checks recorded AI agent traces offline and deterministically, with no API key and no LLM judge: unearned success claims, unauthorized tool calls, prompt injection and personal-data leaks.

Install:

```bash
pip install agentest-ai
```

Then run the bundled refill sample:

```bash
agentest demo refill
agentest demo refill --fixed
```

The first command prints `FAIL  T1-018` and exits 1 on purpose, the way a CI gate would: that exit code is the caught failure, not a broken install. The second judges the corrected build, which passes and exits 0.

## Start here

- [Questions about testing AI agents](faq.md): short answers on pytest, CI, regressions and framework traces.
- [Quickstart](quickstart.md): install to your first verdict on your own trace.
- [Bring your own traces](bring-your-own-traces.md): one copy-paste path per source, from Langfuse, LangSmith, Phoenix, OpenTelemetry, OpenAI Agents SDK, LangGraph and MCP logs to a first result.
- [Testing the 10 agent architectures](testing-the-10-agent-architectures.md): ReAct, Reflexion, Plan-and-Execute and the other listed patterns, with a sample trace and the checks that catch each typical failure.
- [Cookbook](../cookbook/index.md): short recipes by use case.
- [Integrations](integrations.md): LangGraph, CrewAI, OpenAI Agents SDK, Google ADK, MCP, pytest and more.
- [CLI reference](cli-reference.md): commands and options.
- [Contributing](contributing.md): good first issues and how to open a pull request.
- [Google Summer of Code 2027 ideas](gsoc-2027-ideas.md): project ideas for GSoC 2027 contributors, with getting-started steps.

## Questions about testing AI agents

Each guide opens with a short answer and gives working commands.

- [Questions about testing AI agents](faq.md)
- [How to test an AI agent with pytest](how-to-test-an-ai-agent-with-pytest.md)
- [How to test AI agent tool calls in CI](how-to-test-tool-calls-in-ci.md)
- [How to catch AI agent regressions offline](how-to-catch-agent-regressions-offline.md)
- [How to test a LangChain or LangGraph agent](how-to-test-a-langchain-agent.md)
- [How to test a CrewAI agent](how-to-test-a-crewai-agent.md)
- [How to test an OpenAI Agents SDK agent](how-to-test-an-openai-agents-sdk-agent.md)
- [Testing the 10 agent architectures](testing-the-10-agent-architectures.md)

## Notebooks in Colab

No install, no API key. Choose **Runtime → Run all**.

| Notebook | Open |
|---|---|
| agentest in 2 minutes | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb) |
| Testing a LangGraph or CrewAI agent trace | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/langgraph_crewai_trace.ipynb) |
| agentest in pytest and CI | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/pytest_ci.ipynb) |

Source: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) · Landing page: [srpadmanabhuni.github.io/agentest](https://srpadmanabhuni.github.io/agentest/)

If agentest helps you, a star on the GitHub repo helps others find it: https://github.com/srpadmanabhuni/agentest
