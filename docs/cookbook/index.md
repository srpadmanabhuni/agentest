# Cookbook

Short recipes for common agent-testing jobs. Each recipe states the problem, gives a snippet that runs offline with no API key, and shows the output it prints. AiEnsured agentest, an Agentic AI Testing platform, judges recorded traces, so every recipe starts from a trace, a framework log or a bundled sample.

Install once:

```bash
pip install agentest-ai
```

| Recipe | Use it when |
|---|---|
| [Catch a tool call claimed successful with no state change](unearned-success-claim.md) | The agent says "Done" but the tool failed or nothing changed |
| [Find personal or restricted data in tool arguments](pii-in-tool-arguments.md) | A tool call carries a card number or other restricted data |
| [Catch prompt injection that arrives through tool output](prompt-injection-via-tool-output.md) | A document or tool result steers the agent |
| [Check multi-agent handoffs](multi-agent-handoffs.md) | A chain of agents loses context, loops or hides a failure |
| [Gate a pull request in GitHub Actions](gate-a-pull-request.md) | You want a failing agent trace to fail the pull request |
| [Check an agent that uses an MCP server](check-an-mcp-server.md) | The agent calls a tool the server never declared |
| [Judge a LangGraph or CrewAI log](langgraph-or-crewai-log.md) | You have a framework log but no OpenTelemetry traces |

New to agentest? Start with the [2-minute quickstart notebook](../../notebooks/quickstart_2_minutes.ipynb). More recipes in the older format: [docs/recipes](../recipes/README.md).
