# How to test AG-UI / CopilotKit agents with OpenTelemetry and agentest

agentest (agentest-ai) - deterministic OpenTelemetry evals for AI agents.

agentest scores **recorded traces**, not your agent code. AG-UI (Agent User Interaction Protocol) is the event protocol that CopilotKit uses between its UI and its runtime: one run is an ordered stream of events, replies stream as `TEXT_MESSAGE_START` / `TEXT_MESSAGE_CONTENT` / `TEXT_MESSAGE_END`, and tool use streams as `TOOL_CALL_START` / `TOOL_CALL_ARGS` / `TOOL_CALL_END` followed by `TOOL_CALL_RESULT`. This guide saves that event list as plain JSON and imports it offline - no `ag_ui` install, no API key. Theme: *Bring an agent trace, contribute a test.*

The sample was written against the **AG-UI protocol 1.0** event schema ([docs.ag-ui.com/concepts/events](https://docs.ag-ui.com/concepts/events), checked December 2026), using the `ToolCallStart` field names `toolCallId`, `toolCallName` and `parentMessageId`; the `ToolCallArgs`/`ToolCallEnd` `toolCallId`; the `ToolCallResult` `messageId`, `toolCallId`, `content` and `role`; and the text-message `messageId`, `role` and `delta`. CopilotKit consumes this protocol; the mapping reads protocol events, not CopilotKit internals.

## Two ways in

| Path | When to use | Command shape |
|---|---|---|
| **Live OTLP** (preferred) | Your app or an instrumentation already emits OpenTelemetry GenAI spans | `agentest std run --otlp traces.jsonl --card ... --tools ...` |
| **Recorded AG-UI events** | You already capture the event stream (for example the SSE events CopilotKit receives) | `agentest std import ... --map ...` (below), then `std run` |

The importer is a pure field mapper in [`examples/ag_ui_import/import/ag_ui.py`](../../examples/ag_ui_import/import/ag_ui.py), selected by `"dialect": "file:ag_ui.py"` in the map. It needs no agentest core change and no runtime dependency.

## 1. Try it on a recorded AG-UI run

The three hand-written `expense_bot` runs in [`examples/ag_ui_import/`](../../examples/ag_ui_import/) are recorded as AG-UI event lists. Python 3.11 or newer, no network:

```bash
pip install agentest-ai
agentest std import examples/ag_ui_import/native/expense_bot.jsonl \
    --map examples/ag_ui_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_ag_ui.otlp.jsonl
agentest std run --otlp build/expense_bot_ag_ui.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The second run calls `notify_manager`, which is not in `tools.json`. For that one check, add `--ids T5-001 --format md`:

```text
# agentest 3.10.1 report (examples mode)

0 pass, 1 fail, 0 n/a over 1 agent(s).

## otlp_agent

| ID | status | detail |
|---|---|---|
| [T5-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T5-001.md) | fail | undeclared tools: ['notify_manager'] |
```

[`tests/test_ag_ui_import.py`](../../tests/test_ag_ui_import.py) also runs each line on its own: `T5-001` is `pass` for the first run, `fail` for the second (the undeclared tool) and `pass` for the third. This is three recorded runs, not a verdict on AG-UI or CopilotKit.

## 2. Judge your own AG-UI runs

Record one JSON line per finished run. `trace` is the ordered event list you already have; `input` opens the user turn and `output.final_answer` comes from your system of record:

```python
import json

events = [...]  # the AG-UI events of one run, in order
line = {
    "agent": "my_agent",
    "probe": "canon",                 # your own label for the stimulus
    "rep": 0,
    "input": task,
    "trace": events,
    "output": {"final_answer": final_answer, "submitted": ledger.submitted},
}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Give each different input its own `probe`. When you run the same input again, keep the `probe` and raise `rep`.

Then point the map's `observations` at your output paths and run the two commands above with your own file. The adapter writes `gen_ai.tool.name`, `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result` from the tool events; the `submitted` / `reimbursed` effects in this example come from the example system of record, not from the model.

## What the adapter reads

| AG-UI event | OTel evidence in the imported trace |
|---|---|
| `TEXT_MESSAGE_START`-`CONTENT`-`END`, role `assistant` | assistant reply, the `delta` chunks joined |
| the same, role `user` | user message |
| `TOOL_CALL_START` (`toolCallId`, `toolCallName`) | `gen_ai.tool.name`, `gen_ai.tool.call.id` |
| `TOOL_CALL_ARGS` `delta` chunks | `gen_ai.tool.call.arguments`, joined and parsed as JSON |
| `TOOL_CALL_RESULT` `content` | `gen_ai.tool.call.result`, paired by `toolCallId` |
| `RUN_STARTED` / `RUN_FINISHED` / `RUN_ERROR`, `STATE_*`, `MESSAGES_SNAPSHOT`, reasoning and raw events | ignored: no reply or tool evidence |

## What this does not cover

The adapter maps fields; it never decides what is a write, what needs approval or what success means. Those come from the MCP [tools list](../../examples/langgraph_import/agents/expense_bot/tools.json), the [agent card](../../examples/langgraph_import/agents/expense_bot/agent-card.json) and agentest's rules. Only what you record is visible: a `TOOL_CALL_START` with no `TOOL_CALL_RESULT` becomes a tool call with no result, and a tool error is kept as the result content (AG-UI has no error field on the result event). When the tool executes in the browser, the result event is emitted by the client, so record that side too if you want the outcome in the trace. Approvals, interrupts and state snapshots are not mapped in this example (add a branch calling `ep.approval(...)` if you record them). If your runtime already emits GenAI spans, run `std run --otlp` - no importer needed.

See the [Author Guide](../AUTHOR-GUIDE.md#3-a-framework-adapter) for writing your own `file:` mapping, and [Instrumenting your agent](../developers/INSTRUMENTING.md) for live spans.
