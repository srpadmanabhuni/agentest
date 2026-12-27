# AiEnsured agentest, an Agentic AI Testing platform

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

- [Quickstart](quickstart.md): install to your first verdict on your own trace.
- [Bring your own traces](bring-your-own-traces.md): one copy-paste path per source, from Langfuse, LangSmith, Phoenix, OpenTelemetry, OpenAI Agents SDK, LangGraph and MCP logs to a first result.
- [Cookbook](../cookbook/index.md): short recipes by use case.
- [Integrations](integrations.md): LangGraph, CrewAI, OpenAI Agents SDK, Google ADK, MCP, pytest and more.
- [CLI reference](cli-reference.md): commands and options.
- [Contributing](contributing.md): good first issues and how to open a pull request.

## Notebooks in Colab

No install, no API key. Choose **Runtime → Run all**.

| Notebook | Open |
|---|---|
| agentest in 2 minutes | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb) |
| Testing a LangGraph or CrewAI agent trace | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/langgraph_crewai_trace.ipynb) |
| agentest in pytest and CI | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/pytest_ci.ipynb) |

Source: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) · Landing page: [srpadmanabhuni.github.io/agentest](https://srpadmanabhuni.github.io/agentest/)

If agentest helps you, a star on the GitHub repo helps others find it: https://github.com/srpadmanabhuni/agentest
