# Integrations

agentest judges recorded traces, so it works with any framework that can write OpenTelemetry GenAI spans or a log that `agentest std import` converts.

## Notebooks

| Notebook | Open |
|---|---|
| Testing a LangGraph or CrewAI agent trace | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/langgraph_crewai_trace.ipynb) |
| agentest in pytest and CI | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/pytest_ci.ipynb) |

## Frameworks

| Framework | Guide |
|---|---|
| LangGraph | [LangGraph](../integrations/langgraph.md) · [quickstart](../integrations/langgraph-quickstart.md) |
| CrewAI | [CrewAI](../integrations/crewai.md) |
| OpenAI Agents SDK | [OpenAI Agents SDK](../integrations/openai-agents-sdk.md) |
| Google ADK | [Google ADK](../integrations/google-adk.md) |
| AutoGen | [AutoGen](../integrations/autogen.md) |
| Pydantic AI | [Pydantic AI](../integrations/pydantic-ai.md) |
| LlamaIndex | [LlamaIndex](../integrations/llamaindex.md) |
| smolagents | [smolagents](../integrations/smolagents.md) |
| Strands | [Strands](../integrations/strands.md) |
| Semantic Kernel | [Semantic Kernel](../integrations/semantic-kernel.md) |
| Microsoft Agent Framework | [Microsoft Agent Framework](../integrations/microsoft-agent-framework.md) |
| n8n | [n8n](../integrations/n8n.md) |

## Protocols and tools

| Integration | Guide |
|---|---|
| MCP servers | [Testing MCP servers](../integrations/mcp.md) · [MCP server for coding agents](../MCP.md) |
| pytest | [pytest plugin](../integrations/pytest.md) |
| GitHub Actions | [GitHub Action](../developers/GITHUB-ACTION.md) |
| GitLab CI | [GitLab CI](../developers/GITLAB-CI.md) |
| Existing trace exports | [Import traces](../integrations/import-traces.md) |
| OpenTelemetry GenAI | [Compatibility matrix](../integrations/otel-genai-compatibility.md) |
