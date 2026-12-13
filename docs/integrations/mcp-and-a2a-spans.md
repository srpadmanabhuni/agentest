# MCP and A2A spans

agentest reads MCP tool-call spans and A2A send spans as the GenAI operations they record, so traces from MCP or A2A instrumentation reach the existing checks instead of giving n/a.

```bash
pip install agentest-ai
```

Every name below comes from `src/agentest/standards/semconv.yaml` (`reads.mcp` and `reads.a2a`). A span that already sets `gen_ai.operation.name` is read as before.

## MCP (OpenTelemetry MCP conventions)

| Span | Read as |
|---|---|
| `mcp.method.name = tools/call` | An `execute_tool` call. The tool name comes from `gen_ai.tool.name`, else the span name `tools/call {tool}`. Arguments and result come from `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result`. |
| A `tools/call` span whose parent is an `execute_tool` span for the same tool | The transport of that call. It is counted once: the child is kept as a roll-up, and its server, arguments and result fill in what the parent lacks. |
| Other MCP methods (`resources/read`, `prompts/get`, ...) | Kept in the span tree only. They are not tool calls. |

The MCP server is recorded on the tool call as `agentest.mcp.server`, from `mcp.server.name` or else `server.address`.

## A2A (JSON-RPC send methods)

OpenTelemetry has no A2A conventions yet. A span whose JSON-RPC method (`a2a.method` or `rpc.method`, or the first word of the span name) is `message/send`, `message/stream`, `tasks/send`, `tasks/sendSubscribe`, `SendMessage` or `SendStreamingMessage` is read as an `invoke_agent` span of the remote agent. The agent comes from `a2a.agent.name`, `gen_ai.agent.name` or `server.address`. With no agent named, nothing is guessed. The gRPC names `SendMessage` and `SendStreamingMessage` are shared by many services that are not agents (chat, mail, queues), so they count only on an A2A service (`rpc.service` naming A2A, such as `a2a.v1.A2AService`) or on a span that carries an `a2a.*` attribute.

The span gets `agentest.a2a.delegation = true`, `agentest.a2a.agent`, and, when present, `agentest.a2a.task_id` (from `a2a.task.id`) and `agentest.a2a.context_id` (from `a2a.context.id`). An A2A send is a delegation that returns to the caller, so it is not recorded as a handoff. The multi-agent pack reads it through span nesting.

## GenAI span names

A span with no `gen_ai.operation.name` whose name is `execute_tool {tool}` or `invoke_agent {agent}` gets that operation, unless it carries MCP, A2A or RPC attributes.

## Constructed example traces

`tests/fixtures/protocol_spans/` holds constructed example traces for each shape, and `tests/test_otel_protocol_spans.py` checks how they are read.
