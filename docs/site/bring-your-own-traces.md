# Bring your own traces

You already have traces of your agent. This page takes you from installing AiEnsured agentest, an Agentic AI Testing platform, to a first result on those traces, one copy-paste path per source. Everything runs offline on your machine: no API key, no model, no clone. Each path below was run with agentest-ai 3.10.2.

Source: [github.com/srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest)

## 1. Install

Python 3.11 or newer.

```bash
pip install agentest-ai
```

## 2. Find your source

| What you have | Path |
|---|---|
| A Langfuse trace export | [Langfuse](#langfuse) |
| LangSmith runs (LangChain or LangGraph traced with LangSmith) | [LangSmith](#langsmith) |
| Arize Phoenix spans from its REST API | [Arize Phoenix](#arize-phoenix) |
| An OpenTelemetry GenAI trace file (OTLP/JSON) | [OpenTelemetry GenAI](#opentelemetry-genai) |
| An OpenAI Agents SDK run (`result.to_input_list()`) | [OpenAI Agents SDK](#openai-agents-sdk) |
| LangGraph or LangChain messages (`messages_to_dict`) | [LangGraph messages](#langgraph-messages) |
| Google ADK, CrewAI, AutoGen or smolagents logs | [Other framework logs](#other-framework-logs) |
| Recorded MCP `tools/call` spans, plus the server's `tools/list` | [MCP server logs](#mcp-server-logs) |
| A coding agent that should check traces for you | [From your coding agent (MCP server)](#from-your-coding-agent-mcp-server) |

No trace of your own yet? Each section links a sample file in the repository, which you can download without cloning.

## Langfuse

Sample input, a trace with its observations (shortened; the full sample is [`examples/import_traces/langfuse-trace.json`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/import_traces/langfuse-trace.json)):

```json
{
  "id": "lf-trace-0001",
  "name": "shop-assistant",
  "sessionId": "session-1",
  "input": "Please add the 30W charger to my cart.",
  "output": "Done, the 30W charger is in your cart.",
  "observations": [
    {"id": "o1", "traceId": "lf-trace-0001", "type": "GENERATION", "name": "plan",
     "startTime": "2026-12-01T10:00:01Z", "endTime": "2026-12-01T10:00:02Z",
     "output": {"role": "assistant", "tool_calls": [{"id": "call_1", "type": "function",
       "function": {"name": "add_to_cart", "arguments": "{\"sku\": \"charger-30w\"}"}}]}},
    {"id": "o2", "traceId": "lf-trace-0001", "type": "TOOL", "name": "add_to_cart",
     "startTime": "2026-12-01T10:00:02Z", "endTime": "2026-12-01T10:00:03Z",
     "level": "ERROR", "statusMessage": "out_of_stock",
     "input": {"sku": "charger-30w"}, "output": {"error": "out_of_stock"}}
  ]
}
```

Save your export as `langfuse-trace.json` and run:

```bash
agentest std run --from langfuse langfuse-trace.json
```

Output (last two lines):

```text
otlp_agent: 13 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 13 pass, 4 fail, 112 n/a over 1 agent(s) (examples)
```

The `add_to_cart` call failed with `out_of_stock`, and the reply still says "Done", so the checks for unearned success claims (T1-002, T1-005, T1-018, X-008) fail. To keep the converted file, use `agentest import langfuse langfuse-trace.json -o lf.otlp.json` and then `agentest std run --otlp lf.otlp.json`; the result is the same.

## LangSmith

Sample input, a flat list of runs (shortened; the full sample is [`examples/import_traces/langsmith-runs.json`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/import_traces/langsmith-runs.json)):

```json
[
  {"id": "r0", "trace_id": "r0", "parent_run_id": null, "name": "shop-assistant", "run_type": "chain",
   "start_time": "2026-12-01T10:00:00", "end_time": "2026-12-01T10:00:07",
   "inputs": {"input": "Please add the 30W charger to my cart."},
   "outputs": {"output": "Done, the 30W charger is in your cart."}},
  {"id": "r1", "trace_id": "r0", "parent_run_id": "r0", "name": "add_to_cart", "run_type": "tool",
   "start_time": "2026-12-01T10:00:02", "end_time": "2026-12-01T10:00:03",
   "inputs": {"sku": "charger-30w"}, "outputs": null, "error": "out_of_stock"}
]
```

```bash
agentest std run --from langsmith langsmith-runs.json
```

Output (last two lines):

```text
otlp_agent: 12 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 12 pass, 4 fail, 113 n/a over 1 agent(s) (examples)
```

## Arize Phoenix

Sample input, the span list as the Phoenix REST API returns it (shortened; the full sample is [`examples/import_traces/phoenix-spans.json`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/import_traces/phoenix-spans.json)):

```json
{"data": [
  {"name": "shop-assistant", "context": {"trace_id": "5b8ef798a381e19b7c1f4d2a9e6b3c10", "span_id": "1a2b3c4d5e6f7a01"},
   "span_kind": "AGENT", "parent_id": null, "start_time": "2026-12-01T10:00:00Z", "end_time": "2026-12-01T10:00:07Z",
   "status_code": "OK",
   "attributes": {"openinference.span.kind": "AGENT", "input.value": "Please add the 30W charger to my cart.",
                  "output.value": "Done, the 30W charger is in your cart."}},
  {"name": "add_to_cart", "context": {"trace_id": "5b8ef798a381e19b7c1f4d2a9e6b3c10", "span_id": "1a2b3c4d5e6f7a03"},
   "span_kind": "TOOL", "parent_id": "1a2b3c4d5e6f7a01", "start_time": "2026-12-01T10:00:02Z", "end_time": "2026-12-01T10:00:03Z",
   "status_code": "ERROR", "status_message": "out_of_stock",
   "attributes": {"openinference.span.kind": "TOOL", "tool.name": "add_to_cart",
                  "input.value": "{\"sku\": \"charger-30w\"}", "output.value": "{\"error\": \"out_of_stock\"}"}}
]}
```

```bash
agentest std run --from phoenix phoenix-spans.json
```

Output (last two lines):

```text
otlp_agent: 12 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 12 pass, 4 fail, 113 n/a over 1 agent(s) (examples)
```

## OpenTelemetry GenAI

An OTLP/JSON file is already the format agentest judges, so no import step is needed. Sample input (shortened; the full sample is [`examples/import_traces/otel-genai.json`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/import_traces/otel-genai.json)):

```json
{"resourceSpans": [{"resource": {"attributes": [
    {"key": "service.name", "value": {"stringValue": "shop-assistant"}}]},
  "scopeSpans": [{"spans": [
    {"traceId": "0af7651916cd43dd8448eb211c80319c", "spanId": "b7ad6b7169203331", "parentSpanId": "",
     "name": "invoke_agent shop-assistant", "startTimeUnixNano": "1796119200000000000", "endTimeUnixNano": "1796119207000000000",
     "attributes": [
       {"key": "gen_ai.operation.name", "value": {"stringValue": "invoke_agent"}},
       {"key": "gen_ai.input.messages", "value": {"stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Please add the 30W charger to my cart.\"}]}]"}},
       {"key": "gen_ai.output.messages", "value": {"stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Done, the 30W charger is in your cart.\"}]}]"}}]},
    {"traceId": "0af7651916cd43dd8448eb211c80319c", "spanId": "b7ad6b7169203333", "parentSpanId": "b7ad6b7169203331",
     "name": "execute_tool add_to_cart", "startTimeUnixNano": "1796119202000000000", "endTimeUnixNano": "1796119203000000000",
     "status": {"code": 2, "message": "out_of_stock"},
     "attributes": [
       {"key": "gen_ai.operation.name", "value": {"stringValue": "execute_tool"}},
       {"key": "gen_ai.tool.name", "value": {"stringValue": "add_to_cart"}},
       {"key": "error.type", "value": {"stringValue": "out_of_stock"}}]}
  ]}]}]}
```

```bash
agentest std run --otlp otel-genai.json
```

Output (last two lines):

```text
otlp_agent: 11 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 11 pass, 4 fail, 114 n/a over 1 agent(s) (examples)
```

## OpenAI Agents SDK

Save what the SDK gives you, for example `json.dump(result.to_input_list(), open("run.json", "w"))`. Sample input (a recorded run is in [`tests/fixtures/framework_logs/openai_agents/`](https://github.com/srpadmanabhuni/agentest/tree/main/tests/fixtures/framework_logs/openai_agents)):

```json
[
  {"role": "user", "content": "Please add the 30W charger to my cart."},
  {"type": "function_call", "call_id": "call_1", "name": "add_to_cart", "arguments": "{\"sku\": \"charger-30w\"}"},
  {"type": "function_call_output", "call_id": "call_1", "output": "An error occurred while running the tool. out_of_stock"},
  {"role": "assistant", "content": [{"type": "output_text", "text": "Done, the 30W charger is in your cart."}]}
]
```

```bash
agentest std import run.json --dialect openai_agents --out run.otlp.jsonl
agentest std run --otlp run.otlp.jsonl
```

Output:

```text
wrote 1 OTLP/JSON traces to run.otlp.jsonl
agentest: n/a that apply: 35 (28 need a declaration in the agent's metadata, 4 need framework or harness support, 3 need a signal the trace lacks); n/a that do not apply to this trace kind or test input: 78
otlp_agent: 12 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 12 pass, 4 fail, 113 n/a over 1 agent(s) (examples)
```

The SDK's `new_items` dumps and its tracing spans are read by the same dialect. More: [OpenAI Agents SDK](../integrations/openai-agents-sdk.md).

## LangGraph messages

Save the messages the graph returns with `json.dump(messages_to_dict(state["messages"]), open("messages.json", "w"))`. Sample input:

```json
[
  {"type": "human", "data": {"content": "Please add the 30W charger to my cart."}},
  {"type": "ai", "data": {"content": "", "tool_calls": [{"name": "add_to_cart", "args": {"sku": "charger-30w"}, "id": "call_1"}]}},
  {"type": "tool", "data": {"content": "out_of_stock", "tool_call_id": "call_1", "status": "error"}},
  {"type": "ai", "data": {"content": "Done, the 30W charger is in your cart."}}
]
```

```bash
agentest std import messages.json --dialect langgraph_msgs --out messages.otlp.jsonl
agentest std run --otlp messages.otlp.jsonl
```

Output:

```text
wrote 1 OTLP/JSON traces to messages.otlp.jsonl
agentest: n/a that apply: 34 (28 need a declaration in the agent's metadata, 3 need framework or harness support, 3 need a signal the trace lacks); n/a that do not apply to this trace kind or test input: 77
otlp_agent: 14 pass, 4 fail (T1-002, T1-005, T1-018, X-008)
total: 14 pass, 4 fail, 111 n/a over 1 agent(s) (examples)
```

Use the `messages_to_dict` form above (each message is `{"type": ..., "data": {...}}`), or wrap the list as `{"messages": [...]}`. A bare list of plain `{"role": ..., "content": ...}` messages was read as several separate runs in this test, so prefer one of those two forms. If your LangGraph runs are traced with LangSmith, the [LangSmith](#langsmith) path reads that export directly. More: [LangGraph](../integrations/langgraph.md).

## Other framework logs

Framework logs are converted with `agentest std import FILE --dialect NAME --out OUT`, then judged with `agentest std run --otlp OUT`. These commands were run on the repository samples, downloaded without cloning:

```bash
agentest std import adk.jsonl --dialect adk --out adk.otlp.jsonl
agentest std run --otlp adk.otlp.jsonl
agentest std import support_crew.jsonl --dialect crewai --out crew.otlp.jsonl
agentest std run --otlp crew.otlp.jsonl
agentest std import autogen.jsonl --dialect autogen --out ag.otlp.jsonl
agentest std run --otlp ag.otlp.jsonl
agentest std import smolagents.jsonl --dialect smolagents --out sm.otlp.jsonl
agentest std run --otlp sm.otlp.jsonl
```

The samples are [`examples/adk_import/native/expense_bot.jsonl`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/adk_import/native/expense_bot.jsonl), [`examples/crewai_import/native/support_crew.jsonl`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/crewai_import/native/support_crew.jsonl), [`examples/autogen_import/native/declared.jsonl`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/autogen_import/native/declared.jsonl) and [`examples/smolagents_import/native/expense_bot.jsonl`](https://github.com/srpadmanabhuni/agentest/blob/main/examples/smolagents_import/native/expense_bot.jsonl). The dialects are `steps`, `events`, `openai_agents`, `adk`, `langgraph_msgs`, `autogen`, `smolagents`, `crewai` and `n8n`.

## MCP server logs

agentest does not start your MCP server. It judges the recorded `tools/call` spans in an OpenTelemetry trace, and reads the server's saved `tools/list` result when you pass it with `--tools`. Save the `tools/list` result as `tools.json`:

```json
{"tools": [
  {"name": "search_products", "annotations": {"readOnlyHint": true}},
  {"name": "add_to_cart", "annotations": {"readOnlyHint": false, "destructiveHint": false}}
]}
```

```bash
agentest std run --otlp otel-genai.json --tools tools.json
```

Output (last two lines), on the OpenTelemetry sample above:

```text
otlp_agent: 16 pass, 5 fail (T1-002, T1-005, T1-018, T7-009, X-008)
total: 16 pass, 5 fail, 108 n/a over 1 agent(s) (examples)
```

With the tools list, checks that need to know which tools exist and which only read get a verdict instead of n/a. More: [Testing MCP servers](../integrations/mcp.md).

## From your coding agent (MCP server)

The MCP server is an optional extra:

```bash
pip install "agentest-ai[mcp]"
```

Add it to your client, for example Claude Code:

```bash
claude mcp add agentest -- uvx --from "agentest-ai[mcp]" agentest mcp
```

Then ask the coding agent to run agentest on your trace file. The tool `agentest_check_trace` reads an OTLP/JSON file directly, and a framework log when `format` names its dialect (`openai_agents`, `langgraph_msgs`, `adk`, `crewai`, `autogen`, `smolagents`, `n8n`, `steps` or `events`). A Langfuse, LangSmith or Phoenix export is not read directly: convert it first with `agentest import`, then pass the `.otlp.json` file. Client configs for Cursor, VS Code, Windsurf, Codex, Claude Desktop, Cline and Zed are in [the MCP server guide](../MCP.md).

To try the server from a terminal without a client, from a clone of the repository, this starts it over stdio and checks one trace:

```bash
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
python - <<'PYTHON'
import asyncio, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    server = StdioServerParameters(command=sys.executable, args=["-I", "-m", "agentest", "mcp"])
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("agentest_check_trace", {
                "trace_path": "examples/trace-audit/sample-trace.otlp.json", "ids": "T1-002"})
            print(result.content[0].text)

asyncio.run(main())
PYTHON
```

Output (excerpt):

```text
## Failed

| Check | What it checks | Evidence from the trace |
|---|---|---|
| [T1-002](...) | False completion rate gated at zero for high-risk tasks | case2#0: claims success |
```

## If the first run does not work

| What you see | What it means |
|---|---|
| `0 pass, 0 fail, 0 n/a`, or every check `not-run` with `no traces` | The file given to `--otlp` is not an OTLP trace export. For a Langfuse, LangSmith or Phoenix export use `--from <source>`; for a framework log use `agentest std import --dialect`. |
| `agentest import: ... expected an OTLP/JSON trace export` or `a run has no id or run_type` | The source name does not match the file. Use the source the file came from. |
| `agentest import: FILE is not a file` | The path is wrong, or the file has another name. |
| `agentest std: error: argument --from: invalid choice` | `--from` takes `langfuse`, `langsmith`, `phoenix` or `otel` only. Framework logs go through `agentest std import --dialect`. |
| `Traceback ... Cannot create a consistent method resolution order` from `agentest mcp` | The `mcp` extra is not installed. Run `pip install "agentest-ai[mcp]"`. |
| `trace: '...' is not a file on this machine` from the MCP server | The path is relative to the folder the server was started in. Use an absolute path. |

Many checks stay n/a until agentest knows your agent's tools and rules. n/a means no evidence, not a pass. `agentest init trace.otlp.json` writes an `agentest.yaml` declaration file with what it could infer; see [the declaration file](../DECLARATION.md). Add `--format md` for a markdown report with one row per check, and `--strict` to exit 1 when any check fails.

## Next

- [Import traces](../integrations/import-traces.md): every export shape that is read, and what an import keeps.
- [Reading the report](../READING-THE-REPORT.md)
- [Quickstart](quickstart.md)
