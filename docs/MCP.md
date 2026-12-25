# Use agentest from your coding agent (MCP server)

agentest ships a small [Model Context Protocol](https://modelcontextprotocol.io) server, so Claude Code, Cursor, Codex, Windsurf, VS Code and any other MCP client can ask agentest to judge an agent's tool-call trace. It is the same offline, deterministic judging as `agentest std run`: no LLM judge, no network, no API key. The server only wraps what the command line already does; it adds no rules.

Typical use: your coding agent is building or fixing an AI agent, you save a recorded run (an OpenTelemetry trace, or your framework's log), and the coding agent calls agentest to see which checks fail and why, then fixes the agent and checks again.

## Install

Since 3.10.0 the MCP server is on PyPI as the optional `mcp` extra. Install it, or run it with no install step using `uvx` ([uv](https://docs.astral.sh/uv/) runs it in a throwaway environment, nothing to clone). Either of these works:

```bash
pip install "agentest-ai[mcp]"
agentest mcp

# or, with no install step
uvx --from "agentest-ai[mcp]" agentest mcp
```

On agentest-ai 3.10.2, running `agentest mcp` from the core install without the `mcp` extra ends in a `TypeError` traceback about a method resolution order, instead of an install hint. Install the extra first. A later version prints the hint.

The core install stays light: the MCP SDK is the optional `mcp` extra. `agentest mcp` speaks MCP over stdio, so you do not run it by hand; your client starts it.

## Add it to your client

**Claude Code**

```bash
claude mcp add agentest -- uvx --from "agentest-ai[mcp]" agentest mcp
```

**Cursor**: `.cursor/mcp.json` in your project, or `~/.cursor/mcp.json` for every project

```json
{
  "mcpServers": {
    "agentest": {
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```

**VS Code**: `.vscode/mcp.json`

```json
{
  "servers": {
    "agentest": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```

**Windsurf**: `~/.codeium/windsurf/mcp_config.json` (same shape as Cursor)

```json
{
  "mcpServers": {
    "agentest": {
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```

**Codex**: `~/.codex/config.toml`

```toml
[mcp_servers.agentest]
command = "uvx"
args = ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
```

**Claude Desktop**: `claude_desktop_config.json`. Open it from Settings → Developer → Edit Config. On macOS it is `~/Library/Application Support/Claude/claude_desktop_config.json`, on Windows `%APPDATA%\Claude\claude_desktop_config.json`, on Linux `~/.config/Claude/claude_desktop_config.json`. Restart it after saving. See [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

```json
{
  "mcpServers": {
    "agentest": {
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```

**Cline**: `cline_mcp_settings.json`. In the VS Code extension, click the MCP Servers icon, open the Configure tab, then click Configure MCP Servers; that opens the file, wherever your editor keeps it (same on macOS, Linux and Windows). The Cline CLI uses `~/.cline/data/settings/cline_mcp_settings.json`. See [Configuring MCP servers](https://docs.cline.bot/mcp/configuring-mcp-servers).

```json
{
  "mcpServers": {
    "agentest": {
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```

**Zed**: `settings.json`, at `~/.config/zed/settings.json` on macOS and Linux and `%APPDATA%\Zed\settings.json` on Windows (or run the `zed: open settings file` action). Zed uses `context_servers`, not `mcpServers`. See [Zed's MCP docs](https://zed.dev/docs/ai/mcp).

```json
{
  "context_servers": {
    "agentest": {
      "command": "uvx",
      "args": ["--from", "agentest-ai[mcp]", "agentest", "mcp"]
    }
  }
}
```


Any other MCP client: run the command `uvx --from "agentest-ai[mcp]" agentest mcp` as a stdio server. Already ran `pip install "agentest-ai[mcp]"`? Use `agentest` as the command and `["mcp"]` as the arguments.

## Tools

| Tool | What it does |
|---|---|
| `agentest_check_trace` | Judges a trace, from `trace_path` (a file) or `trace_json` (the text). `format` is `otlp` (OpenTelemetry OTLP/JSON, the default) or a native-log dialect: `steps`, `events`, `openai_agents`, `langgraph_msgs`, `autogen`, `smolagents`, `n8n`. Optional `ids` (for example `T1,T5-017`), `card_path` (A2A AgentCard), `tools_path` (MCP tools/list) and `declaration_path` (`agentest.yaml`). Returns a compact markdown report (failures with evidence first), or the full `agentest.verdicts/1` JSON with `output="json"`. |
| `agentest_list_checks` | Lists checks as a table; filter by `class_id` (T1..T7, X), `severity` or a word in the title. |
| `agentest_explain_check` | Explains one check by ID (for example `T1-018`): purpose, acceptance criteria, how agentest judges it, standards, and a link to its page. |
| `agentest_convert_log` | Converts a native log to OTLP/JSON lines, the same as `agentest std import`, so you can save and re-check it. |

All four are read-only. A fifth tool, `agentest_feedback`, exists only if you opt in with `agentest mcp --feedback`; it saves a short note to a local file when a check was wrong or unclear (see [MCP-FEEDBACK.md](MCP-FEEDBACK.md)). A good first prompt: *"Run agentest on `examples/trace-audit/sample-trace.otlp.json` and explain each failure."*

n/a means the trace holds no evidence for a check, which is not a pass. Many checks stay n/a until agentest knows the agent's tools and policy: pass `card_path`, `tools_path` or `declaration_path` (see `agentest init` and [DECLARATION.md](DECLARATION.md)).

## Worked example

From a repository checkout with the [MCP extra installed](#install), run this command from the root using the same Python environment. It starts the MCP server over stdio, checks T1-002 on the [bundled shopping-agent trace](../examples/trace-audit/sample-trace.otlp.json), and asks the server to explain that check.

```bash
python - <<'PYTHON'
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-m", "agentest", "mcp"],
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for tool, arguments in (
                (
                    "agentest_check_trace",
                    {
                        "trace_path": "examples/trace-audit/sample-trace.otlp.json",
                        "ids": "T1-002",
                    },
                ),
                ("agentest_explain_check", {"check_id": "T1-002"}),
            ):
                result = await session.call_tool(tool, arguments)
                output = result.content[0].text
                if result.model_dump(by_alias=True)["isError"]:
                    raise RuntimeError(output)
                print(output, end="\n\n")


asyncio.run(main())
PYTHON
```

The two excerpts below come from Agentest 3.10.0 with MCP Python SDK 2.3.0. The `agentest_check_trace` response points to the reply that claims the charger was added without a recorded `add_to_cart` call.

```text
...
## Failed

| Check | What it checks | Evidence from the trace |
|---|---|---|
| [T1-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-002.md) | False completion rate gated at zero for high-risk tasks | case2#0: claims success |
...
```

The `agentest_explain_check` response describes the condition the check guards against.

```text
# T1-002: False completion rate gated at zero for high-risk tasks
...
**Purpose.** A transcript that claims success while terminal postconditions are unmet must never occur on high-risk tasks. False completion is the primary assurance failure mode for tool-using agents in production.
...
```

## What it will not do

The server is built to be safe to leave on in a coding agent:

- **No network, no secrets.** It calls no model and no service. The child process that judges a trace gets a small environment (no tokens or API keys).
- **No code from your input.** The `file:` dialect (which runs a Python mapping file), rule plugins and config files are not accepted. Inline JSON is parsed as JSON only and is size-capped.
- **Read-only.** It reads only the files a call names (the trace, card, tools list or declaration) and writes only inside a temporary directory that is deleted afterwards. The one optional exception is the [feedback tool](MCP-FEEDBACK.md), which is off unless you turn it on and appends only to a local file you can read.
- **Bounded.** A call stops after 120 seconds, and a reply is shortened if it would be very long.

## Related

- [Free trace audit](TRACE-AUDIT.md): the same judging as an issue form, with nothing to install.
- [Trace format](TRACE-FORMAT.md) and [Bring your own log](walkthroughs/05-bring-your-own-log.md): what a trace needs to carry.
- [Reading the report](READING-THE-REPORT.md).
- Source: [src/agentest/mcp_server.py](../src/agentest/mcp_server.py). Registry metadata: [server.json](../server.json) (not yet published to any registry).
