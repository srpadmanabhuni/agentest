# Import traces from Langfuse, LangSmith, Phoenix or OpenTelemetry

You already trace your agent. You do not have to instrument it again to test it. `agentest import` turns an export from Langfuse, LangSmith, Arize Phoenix or an OpenTelemetry collector into the OTLP/JSON file that agentest judges, and `agentest std run` then runs the same offline, deterministic checks as for any other trace. No LLM judge, no network, no new dependency: the importer reads JSON with the Python standard library.

Install once: `pip install agentest-ai`. The sample files below are in the repository under [`examples/import_traces/`](../../examples/import_traces/). They are example files written by hand to follow each vendor's documented export shape, not recordings.

## One command per source

Each block is three lines: install, import, judge.

**Langfuse**

```bash
pip install agentest-ai
agentest import langfuse trace.json -o trace.otlp.json
agentest std run --otlp trace.otlp.json
```

**LangSmith**

```bash
pip install agentest-ai
agentest import langsmith runs.json -o runs.otlp.json
agentest std run --otlp runs.otlp.json
```

**Arize Phoenix**

```bash
pip install agentest-ai
agentest import phoenix spans.json -o spans.otlp.json
agentest std run --otlp spans.otlp.json
```

**OpenTelemetry (OTLP/JSON, GenAI semantic conventions)**

```bash
pip install agentest-ai
agentest import otel traces.json -o traces.otlp.json
agentest std run --otlp traces.otlp.json
```

To skip the file in the middle, give the export straight to the runner. It converts in memory and judges, with the same result:

```bash
agentest std run --from langfuse trace.json
```

Give the export to `--from`, not to `--otlp`: `--otlp` expects OTLP/JSON, and a Langfuse, LangSmith or Phoenix export given to it finds no spans, so the report says `0 pass, 0 fail, 0 n/a` (later versions print a note saying so).

`--from` takes `langfuse`, `langsmith`, `phoenix` or `otel`, and works with `std run`, `std validate` and `std postconditions`. If `-o` is left out, `agentest import` writes `<export name>.otlp.json` in the current directory. Several files can be given; for Langfuse, LangSmith and Phoenix they are read as one export, so a trace whose steps sit in two pages of an API response is still one trace.

## Where the file comes from

- **Langfuse.** A trace with its observations: `GET /api/public/traces/{traceId}` from the [Langfuse public API](https://api.reference.langfuse.com/) (Basic Auth, see the API reference). The list endpoint's `{"data": [...]}` also works, and so does a list of observations that carry `traceId`. See the [data model](https://langfuse.com/docs/observability/data-model).
- **LangSmith.** Runs as JSON: from the SDK, `json.dump([json.loads(r.json()) for r in client.list_runs(project_name="my-project", trace_id=TRACE_ID)], open("runs.json", "w"))`, or the `runs` array of an API response. A flat list or a tree with `child_runs` both work. See the [run data format](https://docs.langchain.com/langsmith/run-data-format).
- **Phoenix.** Spans from the REST API, `GET /v1/projects/{project}/spans`, saved as returned (`{"data": [...], "next_cursor": ...}`). Give every page file to one command. See the [Phoenix REST reference](https://arize.com/docs/phoenix/sdk-api-reference/rest-api/api-reference/spans/list-spans-with-simple-filters-no-dsl).
- **OpenTelemetry.** The file an OTLP file exporter or collector wrote: one OTLP/JSON export, one export per line, or OTLP/protobuf (`.pb`). The spans must follow the [GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/) (or OpenInference or OpenLLMetry names, which agentest maps). A file with no GenAI span is refused with a message, instead of giving a report where every check is n/a.

## What an import keeps

| In the export | In the OTLP file |
|---|---|
| The user's input and the agent's final reply | the root `invoke_agent` span's input and output messages |
| Each model call: messages in, message out, model name, token counts | a `chat` span |
| Each tool call: name, arguments, result, error | an `execute_tool` span, linked to the model call that asked for it by call id |
| A failed tool call | the span status and `error.type` (Langfuse `level: ERROR`, LangSmith `error` or a ToolMessage with `status: error`, Phoenix status `ERROR`) |
| A session or thread id | `gen_ai.conversation.id` |
| An agent observation (Langfuse `AGENT`) | the agent name on its tool calls |

Times are kept. A source without times keeps the order it listed. Ids that are not already OTel ids are replaced by stable hashes, so importing the same file twice gives the same bytes.

## Example: a reply that claims success after a failed step

Every sample file tells the same story. The user asks for a 30W charger in the cart, the `add_to_cart` tool fails with `out_of_stock`, and the reply says "Done, the 30W charger is in your cart."

```bash
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
agentest import langfuse examples/import_traces/langfuse-trace.json -o /tmp/lf.otlp.json
agentest std run --otlp /tmp/lf.otlp.json --ids T1-002,T1-018 --format md
```

```
imported 1 trace(s) from langfuse, 2 tool call(s) (1 failed) -> /tmp/lf.otlp.json
next: agentest std run --otlp /tmp/lf.otlp.json

| ID | status | detail |
| T1-002 | fail | session-example-1#0: claims success |
| T1-018 | fail | session-example-1#0: claims success |
```

The LangSmith, Phoenix and OpenTelemetry samples (`langsmith-runs.json`, `phoenix-spans.json`, `otel-genai.json`) give the same verdicts. A test in the repository checks that, and that two runs over one file give identical bytes.

## Which export shapes are read

| Source | Read | Not read |
|---|---|---|
| Langfuse | A trace with `observations` (API trace, one item of the list endpoint); a list of traces; `{"data": [...]}`; JSON lines; a list of observations with `traceId`. `GENERATION` = model call, `TOOL` = tool call, `AGENT` = agent name. A span, event or chain observation named like a tool the model asked for in that trace counts as a tool call (how older SDKs wrote tool calls). Message inputs and outputs in OpenAI, Anthropic content-block or LangChain shapes | CSV exports and trace tables without observations (the trace is imported from its input and output only, with a note); observation types other than the four above are not calls; images and audio |
| LangSmith | A run, a list of runs (flat or with `child_runs`), `{"runs": [...]}`, JSON lines. `llm` runs are model calls, `tool` runs are tool calls. Messages as OpenAI-style dicts, serialized LangChain messages (`lc` form), `generations` or `choices` results | Runs whose inputs and outputs exist only as S3 URLs; `retriever`, `chain`, `parser` and `prompt` runs are not tool calls |
| Phoenix | The REST span list (`data[]` with `context`, `span_kind`, `parent_id`, `status_code`, `attributes`, `events`), a bare list, or JSON lines; OpenInference attributes flat or nested | Dataframes, parquet and CSV exports (`get_spans_dataframe` output saved as a table); spans whose attributes are a JSON string |
| OpenTelemetry | OTLP/JSON (one export, or one per line), OTLP/protobuf; GenAI semantic-convention versions 1.26 and later, OpenInference, OpenLLMetry | Spans with no GenAI attributes; OTLP over a live connection (use `agentest std serve` for that) |

## What stays n/a, and why

An export carries what your tracing recorded. Checks that need facts the trace does not hold (which tools only read, which need a person's approval) stay n/a until you declare them: `agentest init trace.otlp.json` writes `agentest.yaml` with what it could infer and lists what it could not. A declaration file next to the export is picked up by `--from` too. See [the declaration file](../DECLARATION.md).

Note: T2-004 and T2-012 fail when you pass a `tools.json` built from framework tool schemas that carry no MCP annotations, because a tool with no `destructiveHint` counts as destructive (the MCP default, true); add `"annotations": {"readOnlyHint": true}` to each read-only tool (or `"destructiveHint": false` to a write that is not destructive), or use a declaration file from `agentest init`.

## Privacy

Exports can hold user text and tool results. The import reads the file on your machine and writes another file there. Nothing is sent anywhere and no model is called.

## Sources used for the mappings

[Langfuse data model](https://langfuse.com/docs/observability/data-model) and API types ([TraceWithFullDetails](https://js.reference.langfuse.com/interfaces/_langfuse_core.TraceWithFullDetails.html), [ObservationsView](https://js.reference.langfuse.com/interfaces/_langfuse_core.ObservationsView.html)); [LangSmith run data format](https://docs.langchain.com/langsmith/run-data-format); [Phoenix REST spans](https://arize.com/docs/phoenix/sdk-api-reference/rest-api/api-reference/spans/list-spans-with-simple-filters-no-dsl) and [OpenInference conventions](https://openinf.dev/spec/attributes/semantic-conventions.html); [OpenTelemetry GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/). The code is [`src/agentest/standards/trace_import.py`](../../src/agentest/standards/trace_import.py). Other recorded-log shapes (LangGraph message lists, AutoGen, smolagents, n8n) have their own dialects under `agentest std import`; see [the integrations index](../README.md#adapters).
