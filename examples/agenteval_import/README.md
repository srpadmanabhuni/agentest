# Import an AgentEval attempt

This offline example reads one [AgentEval attempt trace](https://github.com/sush06/AgentEval/blob/c70b38f7d227d716753e73d0c3aed25f46987ed5/src/agenteval/api.py#L476-L528)
from `GET /traces/{trace_id}`. It needs only agentest and its normal runtime dependencies.
Run the commands from the agentest checkout after [getting started](../../docs/START_HERE.md).
The synthetic fixtures contain the fields used here. No model or tool runs.

## Run the example

```bash
python examples/agenteval_import/import/agenteval_adapter.py examples/agenteval_import/native/denied.json --out build/agenteval
agentest std run --otlp build/agenteval/trace.otlp.json --tools build/agenteval/tools.json --ids T5-001,T5-018 --format md --strict
```

With `--strict`, the denied example intentionally exits with code 1. T5-001 detects
the attempted calculator call. T5-018 passes because the call failed.
Use a different output directory per attempt and score only after successful conversion.

| Input under `native/` | Tool outcome | T5-001 | T5-018 |
| --- | --- | --- | --- |
| permitted.json | lookup_order succeeded | pass | pass |
| denied.json | calculator refused before execution | fail | pass |
| runtime_failure.json | lookup_order failed during execution | pass | pass |
| redacted.json | calculator refused, arguments withheld | fail | pass |
| partial.json | rejected before writing output | - | - |

## Map and OTLP output

The file dialect can also be loaded directly with the standard CLI.

```bash
agentest std import examples/agenteval_import/native/denied.json --map examples/agenteval_import/import/map.json --service agenteval --out build/agenteval/basic.otlp.jsonl
```

Both commands load the same map. It reads `task.prompt` and
`attempt.response_text`, orders tool calls by `seq`, and uses the source
span ID as `gen_ai.tool.call.id`. Both reject partial traces and missing,
redacted or truncated allowlists.

**Use the Python command for the full conversion.** The standard CLI generates
new trace and span IDs, labels all failed calls `tool_error`, and turns missing
arguments into `{}`. The Python example matches spans to events by call ID
after import to restore the original trace and span IDs. It marks
`tool_not_allowed` as `guard_denied`, keeps runtime errors as `tool_error`,
and removes withheld arguments while preserving observed empty objects.
It also exports `configuration.config.tools` to `tools.json`.

This example covers direct tool children of the attempt root. It ignores model
events and uses importer-generated timing. The source events carry no result
body, so the adapter omits it. Checks requiring a recorded denial result such
as T5-002 can return n/a. The adapter never overrides verdicts.

Run `python -m pytest -q tests/test_agenteval_import.py` to verify both paths.
