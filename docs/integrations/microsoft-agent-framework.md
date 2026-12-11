# How to test Microsoft Agent Framework agents with agentest

Import a recorded Microsoft Agent Framework run into OpenTelemetry GenAI spans, then run agentest against the
resulting trace. The [offline expense-bot example](../../examples/microsoft_agent_framework_import/README.md)
includes the recording snippet and both commands. See the [install guide](../INSTALL-AND-QUICKSTART.md) for the CLI.

Microsoft Agent Framework is the successor to AutoGen and Semantic Kernel. The example is written against
**Microsoft Agent Framework Python 1.27.0** (`agent-framework` on PyPI, released 8 Dec 2026).

## Choose an input

| Input | Command |
|---|---|
| Recorded run messages (`Message.to_dict()`) with function calls and results | `agentest std import … --map …`, then `agentest std run --otlp …` |
| Existing OTLP export with GenAI agent and tool spans | `agentest std run --otlp … --card … --tools …` |

Use an [A2A AgentCard](../developers/AGENT-CARD.md) and an MCP-style tools list to describe the agent and its
tools. Use the same tool names in the recording, card, and tools list. For direct OTLP export, see
[Instrumenting an agent](../developers/INSTRUMENTING.md).

## Import recorded messages

Each JSONL row keeps the run's messages under `messages`, one `Message.to_dict()` per item. In 1.27.0 a message
has a `role` and a `contents` list, and every content item is the unified `Content` type with a `type`
discriminator. See the [`agent_framework` types source](https://github.com/microsoft/agent-framework/blob/main/python/packages/core/agent_framework/_types.py).

| Content item | How it maps |
|---|---|
| `text` | User text after the run input becomes a user message. Non-empty assistant text becomes an assistant message. An assistant message that only holds function calls still counts as a model turn. |
| `function_call` | Each call becomes an `execute_tool` span with its `name` and `call_id`. `arguments` can be an object or a JSON string, and a malformed string is kept under `raw`. |
| `function_result` | The result joins its call by `call_id`, so results can arrive in a different order from the calls. The SDK serializes the result to a string, which the mapper keeps verbatim. Function results arrive in `tool` messages. |

The [mapping file](../../examples/microsoft_agent_framework_import/import/map.json) loads an
[example-local mapper](../../examples/microsoft_agent_framework_import/import/agent_framework_adapter.py). It needs
no `agent-framework` package and makes no model or network call. Other content types, such as reasoning, usage,
images and hosted tools, are not read.

A failed function invocation carries `exception` on the result item. The SDK replaces the exception text with the
fixed marker `FunctionInvocationError`, and the mapper marks that tool span as an error. For a custom failure
that your tool returns as ordinary text, export a GenAI tool span with an error status instead.

## Evidence available from the recording

The mapper keeps text and tool evidence in the recorded message order. The standard importer exports normalized
tool and chat spans on a replay clock. Keep the original JSONL for a message-by-message transcript. Media,
provider internals, and timings are outside this example. Record actual side effects and approvals separately from
the conversation, then point the observations map at those fields. A result saying an expense was paid is a tool
response, while a ledger entry is evidence that the payment occurred.
