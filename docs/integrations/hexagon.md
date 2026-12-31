# Import a Hexagon external run

A completed run tells you the worker finished. To check whether the bot paid a
claim, you need the tool calls and a separate record of the effect. Try the
[offline expense example](../../examples/hexagon_import/README.md) first.

## Record a case

The [recorder](../../examples/hexagon_import/record.py) uses the Hexagon Python SDK
0.2.0. With the SDK installed and a local control plane running, you can write
the four invented traces to four new runs and read them back:

```bash
mkdir -p build
python examples/hexagon_import/record.py > build/expense_recorded.jsonl
```

Use that file as the input to the same import command. The script writes events
only. No expense tool runs or money moves. Leave it out of offline tests.

For an existing job, call `read_trace(client, run_id)` in the recorder with the
ID of a completed `expense-demo` run. It reads each page after the previous
page's last event ID. Put the returned list under `trace` in one JSON object
per run, alongside the test harness's `agent`, `probe`, `rep`, `input` and
`output`. Keep the harness observations tied to that same run.

## What the adapter can see

The default SDK projection omits arguments and results. The example uses
`run.emit(source_id, type, data)` with three application-defined event types.
Use invented values or redact fields before recording them.

| Type | Data | Imported as |
| --- | --- | --- |
| `expense.call` | `call_id`, `name`, `args` | Tool span in call order |
| `expense.result` | `call_id`, `result`, optional `error` | Result of the matching call, even if replies arrive out of order |
| `expense.reply` | `text` | Assistant message |

A missing result stays unknown. A second result for the same call is rejected.
The [map](../../examples/hexagon_import/import/map.json) takes the final answer,
pending claims and reimbursements from the fixture's output. A tool request on
its own provides no evidence that a reimbursement went through.
