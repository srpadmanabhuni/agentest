# Interop: the agentest.verdicts/1 document

This page is the reader-side contract for the one interchange document agentest writes: **`agentest.verdicts/1`**. It says what a program that reads the document (a CI gate, a dashboard, an audit tool, another test runner) may rely on, and how the format is allowed to change. People reading a report should start with [READING-THE-REPORT.md](READING-THE-REPORT.md) instead.

## Getting the document

```bash
agentest std run --otlp run.otlp.json --format json --out verdicts.json   # or omit --out to print it on stdout
```

With `--format json` and no `--out`, the document is the only thing on stdout. With `--out FILE`, the run summary goes to stdout and the document goes to the file.

`--json FILE` is **not** this document: it writes the internal verdict map `{agent: {check_id: {status, detail}}}`, which has no identifier and no schema. `agentest std diff` reads both shapes; anything else should read `--format json`.

## Schema

- Identifier: the `schema` member, always `agentest.verdicts/1`.
- Schema file: [`src/agentest/standards/schemas/verdicts.schema.json`](../src/agentest/standards/schemas/verdicts.schema.json), JSON Schema draft 2020-12. It also ships in the wheel at `agentest/standards/schemas/verdicts.schema.json`.
- Machine-fetchable URL (the `$schema` member of every document, and the schema's `$id`): `https://raw.githubusercontent.com/srpadmanabhuni/agentest/main/src/agentest/standards/schemas/verdicts.schema.json`. This URL returns the JSON bytes, not an HTML page.
- Conformance corpus: [`tests/contract/verdicts/`](../tests/contract/verdicts/). Every `valid-*.json` must be accepted by a conforming reader and every `invalid-*.json` must be rejected. [`tests/test_verdicts_contract.py`](../tests/test_verdicts_contract.py) runs the corpus, and real CLI output, on every change.

## Members a reader may rely on

| Member | Type | Always present | Meaning |
|---|---|---|---|
| `schema` | string | yes | `agentest.verdicts/1` |
| `$schema` | string | yes (in agentest's output) | URL of the schema |
| `tool.name`, `tool.version` | string | yes | `agentest` and the version that wrote the document |
| `mode` | `strict` or `examples` | yes | the judging mode; verdicts can differ by mode |
| `results[]` | array | yes | one row per (agent, check) |
| `results[].agent`, `.id`, `.status`, `.detail` | string | yes | the agent, the check id, the verdict, a human sentence of evidence |
| `trials[]` | array | only when a task has 2+ runs | report-only trial metrics; never change a verdict |

Optional members are listed under *Optional members* below.

`detail` is prose for people. Do not parse it.

## The four statuses, and what a gate should do

| Status | Meaning | Gate rule |
|---|---|---|
| `pass` | the check ran and the evidence satisfied it | count as a pass |
| `fail` | the check ran and the evidence contradicted it | block when the check is blocking for you |
| `n/a` | the check could not be judged: the evidence it needs is absent (`detail` names the missing signal) | not a pass; a gate that must prove a check should treat it as unproven and block |
| `not-run` | no evidence at all was supplied for that agent (no traces, no recorded runs) | not a pass; a document made only of these is evidence of nothing |

The set is closed. A fifth status would be a breaking change.

## Invariants

The /1 schema does not enforce these, but agentest's output keeps them and the corpus tests them:

1. **One row per (agent, id).** A reader may key rows by the pair.
2. **At least one row.** An empty `results` is not a clean run; treat it as an error.

The rows are not ordered. Do not rely on their order.

## Stability promise

- A **breaking change** (removing or renaming a member, changing a member's type or meaning, a new required member, a fifth status, tightening what validates) bumps the identifier to `agentest.verdicts/2`, published alongside /1 with a migration note.
- An **additive change** (a new optional member) can appear within /1. Readers must ignore members they do not know.
- Every change to the format must keep the conformance corpus passing.

## Optional members (added within /1)

Readers must ignore members they do not know. The schema allows extra members at the root, in each result and in each trial row, so a document from a newer agentest still validates against an older reader's expectations. agentest writes these optional members today:

| Member | Meaning |
|---|---|
| `summary` | `total` rows, `checks` (distinct check ids), `by_status` counts and `by_agent` counts. It always agrees with `results`; a document whose summary disagrees with its rows is non-conforming |
| `selection` | what was run: `applied` (true when `--ids`, `--pack`, `--profile` or `--agent` narrowed the run), the `ids`, `pack`, `profile` and `agent` values, and `inputs` (whether a config, card, tools file or declaration was in force) |
| `run` | only with `--run-id`: `run_id` (`--run-id auto` makes a ULID, new for every invocation; pass the same ID to two runs, for example a strict and an examples run, to join their documents) and `started_at` / `finished_at` (ISO-8601, UTC) |
| `catalog_version` | the catalogue revision the checks were built from |
| `warnings` | warnings about the trace shape, present only when there is one. `kind: trace_fragments` means one run's spans arrive under more than one trace id, so the run is judged as partial cases; the entry names the `trace_ids`, the `cases` and why. Verdicts are unchanged |
| `results[].severity`, `.category`, `.title` | the check's catalogue severity (lower case), class and title, so a gate can block on a failed `critical` check without a second file |
| `results[].na_cause` | only on an n/a: what the check is waiting for. `declaration` (a fact the agent's own metadata must state), `related_inputs` (related test inputs, such as the members of a metamorphic relation), `framework` (something a framework or harness emits: handoffs, a run duration, a multi-turn conversation), `signal` (anything else the trace does not carry yet), and, for checks that do not apply to the run, `input` (a test input the run did not include), `scope` (the agent's own metadata rules the check out, such as `capabilities.retrieval: false`) or `kind` (the trace kind); `config` when configuration disabled it. `summary.na_by_cause` counts them per agent |

A document without these members (for example one written by an older version) is still a conforming /1 document.

## Exit codes

| Code | When |
|---|---|
| `0` | the run completed and nothing asked it to fail (a `fail` without `--strict` still exits 0) |
| `1` | `--strict` and at least one `fail`; or `--max-na N` and more than N checks that apply to the run are `n/a` (results with `applies: false` are not counted) |
| `2` | unusable input: a missing path, an unreadable trace, an unknown check id, a bad `--agents` directory |

Each row is pinned by [`tests/test_cli_exit_codes.py`](../tests/test_cli_exit_codes.py).

## From Python

```python
import agentest
doc = agentest.run("run.otlp.json", ids="T1-001,T5-004").to_document()
```

`Result.to_document()` returns the same document as `agentest std run --format json` for the same input, including `run` only when you pass `run=...` and the report-only `trials`.

## Worked example: gate on the document

[`examples/integrations/verdicts_consumer.py`](../examples/integrations/verdicts_consumer.py) is a standard-library reader and gate:

```bash
agentest std run --otlp examples/first_trace/trace.otlp.json --format json --out /tmp/v.json
python examples/integrations/verdicts_consumer.py /tmp/v.json                # exits 1: some checks are unproven
python examples/integrations/verdicts_consumer.py /tmp/v.json --block T1-004,T5-004   # exits 0: both blocking checks pass
```

It prints the counts by status, fails when a blocking check is not `pass`, and can write a flat case list (`--cases-out cases.jsonl`) for other tooling.

See also: [NO-LOCK-IN.md](NO-LOCK-IN.md), [USER-GUIDE.md](USER-GUIDE.md), [developers/REFERENCE.md](developers/REFERENCE.md).
