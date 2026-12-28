# Google ADK

agentest judges what an ADK agent did, from its recorded session: tool calls, their arguments and order, transfers between agents, and what the agent said it did. Offline and deterministic, with no LLM judge.

## Judge an ADK session (built-in `adk` dialect)

Save the session ADK already keeps, then import it as it is:

```python
import json
session = await runner.session_service.get_session(app_name=APP, user_id=USER, session_id=SID)
json.dump(session.model_dump(mode="json", by_alias=True), open("session.json", "w"))
```

```shell
agentest std import session.json --dialect adk --tools tools.json --out run.otlp.jsonl
agentest std run --otlp run.otlp.jsonl --card agent-card.json --tools tools.json
```

The dialect reads the session's `events` (camelCase or snake_case keys, so `event.model_dump(mode="json")` works too):

| Event field | Becomes |
|---|---|
| `content.parts[].functionCall` (`name`, `args`, `id`) | a tool call, made by the event's `author` |
| `content.parts[].functionResponse` (matched on `id`, else on `name`) | that call's result; an `error` in the response or an `errorCode` on the event marks it failed |
| `transfer_to_agent` call / `actions.transferToAgent` | a handoff from the author to that agent, not a tool call |
| `content.parts[].text` from an agent | the agent's message; the last one is the final answer |
| later `user` text events | user turns (multi-turn sessions) |
| event `timestamp` | tool start and end times and the run's duration |

Streamed partial events and thought parts are skipped. Several sessions: pass several files, or write one `{"input": ..., "trace": [events]}` record per JSONL line.

The recorded sessions in [`tests/fixtures/framework_logs/adk/`](../../tests/fixtures/framework_logs/adk/) come from a real ADK run (agents, tools, transfer and runner are ADK's own; the model is scripted, so no API key is needed; `record_adk.py` re-records them). `tests/test_framework_dialects.py` checks their tool calls, transfer and verdicts.

## Mapping-file route (older example)

agentest can also import ADK events through a local mapping adapter (`file:adk_adapter.py`). The built-in `adk` dialect above replaces it for new work; the example stays for the comparison with the LangGraph reference.

This example targets the Google ADK Python package version **2.15.0**.

## Try the bundled example

The bundled expense-bot JSONL file contains four hand-authored representative fixtures. They demonstrate the expected event shape; they are not recordings exported from a live ADK session.

From the repository root, run:

```bash
agentest std import examples/adk_import/native/expense_bot.jsonl \
  --map examples/adk_import/import/map.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json \
  --service expense_bot \
  --out build/expense_bot_adk.otlp.jsonl

agentest std run --otlp build/expense_bot_adk.otlp.jsonl \
  --card examples/langgraph_import/agents/expense_bot/agent-card.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The fixture uses the same expense-bot evaluation definitions as the [LangGraph example](../../examples/langgraph_import/). The ADK import regression tests compare its evaluation verdicts with the LangGraph reference.

## Import your own ADK events

Serialize your recorded ADK session into JSONL, with one episode object per line. The adapter expects an episode containing a `trace` array. Each event can include an `author` and `content.parts` array.

Text parts are read from `text`. Tool calls are read from `functionCall` or `function_call` and use the function name, arguments, and optional call ID. Tool responses are read from `functionResponse` or `function_response` and matched to calls by ID, with a function-name fallback when an ID is unavailable.

An event-level error or an error value in a matched function response marks the corresponding tool call as failed. User-authored text is not emitted as an assistant message.

## Configure the mapping

Use the local adapter file as the dialect in your mapping JSON:

```json
{
  "dialect": "file:adk_adapter.py",
  "framework": "Google Agent Development Kit (ADK)"
}
```

The bundled mapping also defines the fixture's output observations. Its `final_answer`, `pending`, and `executed` fields are mapped from the episode's `output` object.

## Parallel tool calls and the merged-tools span

When a model asks for several tools in one turn, an ADK trace can carry one more `execute_tool` span after the individual calls, named `execute_tool (merged)` with the tool name `(merged tools)` and no arguments. It summarises calls that already have spans of their own, so it is not a call. The reader sets it aside: T5-001, T5-018 and T1-007 do not count it as an undeclared or state-changing tool, and tool-call counts do not include it. A real tool that is not in your tool list still fails.

The rule is generic. A span is a roll-up when it carries `agentest.span.rollup=true` (any trace may set it), or when its tool name is a placeholder listed under `rollup` in `src/agentest/standards/semconv.yaml` and it records no real arguments. Set `agentest.span.rollup=false` to have such a span judged as a tool.

The regression fixtures in `tests/fixtures/rollup_spans/` are hand-built from that span shape, not exports from a live ADK session.

## Fewer n/a

ADK events already carry timestamps and the final reply. The n/a that remain on a session are mostly facts only your team knows (which tool must come before which, roles, compensations). Each is one line. The checks that compare a request with a related input, such as a paraphrase, do not apply unless that related input is recorded too: [Fewer n/a on framework imports](fewer-na.md).

## Read-only tools in plain Python and ADK recordings

Plain Python and ADK function tools do not emit MCP `annotations.readOnlyHint` metadata automatically. Without a declaration, checks such as `NT-048` treat undeclared tools conservatively as writes, so a read-only retrieval tool whose query string is shortened or rephrased can fail unless declared.

When using `agentest.record(...)` and `rec.check(...)`, pass the `tools` dict (or a path to `tools.json`) directly:

```python
import agentest

TOOLS = {"tools": [{"name": "search_documents", "annotations": {"readOnlyHint": True}}]}

with agentest.record("adk-rag", question, tools=TOOLS) as rec:
    ...

result = rec.check(ids=["NT-048"])
# Or override `tools` on check / standalone runs:
# result = rec.check(tools="tools.json", ids=["NT-048"])
```

`rec.check(...)` inherits `tools` from `agentest.record(..., tools=...)` by default and overrides it when `tools=` is passed to `rec.check(...)`. Only set `readOnlyHint: True` on tools that do not modify external state.

## Scope and limitations

The adapter is offline and works from recorded event data. It does not start an ADK runtime, invoke a model, or make network requests.

The bundled fixtures are illustrative, not verified live ADK exports. Before using the adapter with production sessions, validate the serialized event structure and tool-call/response pairing against actual ADK session data.

Regression coverage is provided by `tests/test_adk_import.py` and `tests/test_rollup_spans.py`.

## See also

- [ADK import example](../../examples/adk_import/)
- [LangGraph integration](langgraph.md)
