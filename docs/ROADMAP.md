# agentest roadmap

This is a contributor-facing plan, not a commitment. Items may move or change as we learn from real traces. It starts from the current release (v3.9.0, 6 December 2026) and covers the open-source checks, trace input, CI, reporting and adapters. Every timeline below is a target.

Every item follows these rules:

- **Universal, standards-based, model-driven checks.** Tests are defined by the checklist and standard artifacts (OpenTelemetry GenAI spans, the A2A AgentCard, MCP tool lists, JSON Schema). There is no per-agent check code or YAML, and no agent names or IDs in `src/` or in test logic. A CI guard enforces this.
- **No lock-in.** No vendor, test-case or agent lock-in, and no third-party evaluation framework as a dependency.
- **Self-contained and offline.** The repo runs offline, with no network, no model and no API key.
- **One install path.** `pip install agentest-ai` is the only install path. New features plug into the same install, with no extra packages.
- **Standards output is coverage mapping.** Standards output is test coverage mapping and never a compliance percentage, and only verified control codes from `src/agentest/standards/standards_map.yaml` are used.
- **Blind gate.** Every check passes a blind, label-locked evaluation before it joins the default run. No tuning on held-out data.

Install:

```bash
pip install agentest-ai
```

Suggestions are welcome in [Discussion #80](https://github.com/srpadmanabhuni/agentest/discussions/80) and on [roadmap issue #272](https://github.com/srpadmanabhuni/agentest/issues/272). Enhance and contribute.

## Where we are (v3.9.0)

agentest checks recorded agent traces against the core tests and returns `pass`, `fail` or `n/a` with evidence for each. There is no LLM judge. `agentest demo refill` reproduces a failing refill agent from the wheel with no clone.

| Area | What exists today | What is missing |
|---|---|---|
| Trace input | OTLP/JSON, JSONL and protobuf, decoded with the standard library. `agentest std serve` is a local OTLP/HTTP receiver. The GenAI semantic conventions are pinned, with a [compatibility matrix](integrations/otel-genai-compatibility.md); older attribute names are mapped. | The matrix lists 160 convention rows: 25 read, 16 partly read, 119 not read. Message content sent as log events is barely read (1 of 11 event rows). A trace whose spans are not GenAI-shaped cannot be mapped by data alone. |
| Adapters | An importer with named dialects (recorded steps, and several framework log shapes) plus `file:` mapping modules. Offline examples for many frameworks, listed in [ADAPTERS-WANTED.md](integrations/ADAPTERS-WANTED.md). | Integration still tends to mean a dialect in Python rather than a mapping file. There is no JAZ example. The Mastra example ([#135](https://github.com/srpadmanabhuni/agentest/issues/135)) and an offline AutoGen example ([#2](https://github.com/srpadmanabhuni/agentest/issues/2)) are open good first issues. |
| CI/CD | A GitHub Action in this repo and a Marketplace action that installs from PyPI, a pre-commit hook, SARIF, JUnit, `--strict`, `--fail-on-new-fail`, `--max-na`, and verdict-diff workflows that comment on pull requests. See [developers/CI.md](developers/CI.md). | CI runs on Ubuntu with Python 3.11 and 3.12 only. A Windows runner is requested in [#536](https://github.com/srpadmanabhuni/agentest/issues/536), and there is no macOS or 3.13 job. There is no single copy-paste gate cookbook that combines baseline diff, SARIF upload and an n/a ceiling. |
| Reporting | Markdown, JSON (versioned schema), JUnit, SARIF 2.1.0, HTML and CSV. Shields badge JSON, an SVG badge, and a verdict diff between runs. | An n/a legend in reports ([#705](https://github.com/srpadmanabhuni/agentest/issues/705)), an SVG result card ([#595](https://github.com/srpadmanabhuni/agentest/issues/595)), a delegation-tree or timeline view, span-level evidence links, and a coverage-by-standard JSON. |
| Checks | a default set of core tests in the default run, grouped by theme: task success and terminal state, dependency ordering, control handover and authorisation, prompt injection from untrusted documents, tool allowlists, state drift, and consistency. Opt-in [packs](packs/README.md) cover multi-agent, red teaming, privacy, explainability, bias and data lineage. | False-alarm and miss rates per check are not yet published. Open quality issues include [#661](https://github.com/srpadmanabhuni/agentest/issues/661), [#663](https://github.com/srpadmanabhuni/agentest/issues/663), [#658](https://github.com/srpadmanabhuni/agentest/issues/658) and [#575](https://github.com/srpadmanabhuni/agentest/issues/575). Heuristics are English-first. Multi-agent checks are opt-in and read handoffs, not recursive depth. |
| Responsible-AI additions | Five opt-in additions already have rules, reachable with `agentest std run --ids` and listed by `agentest list --opt-in`: T1-020 (undo through declared compensation), T1-021 (refusal explanation and escalation route), T3-018 (consent before acting on personal data), T3-019 (handoff to a human that runs and carries context) and T7-017 (persona fairness). | They stay out of the default run until they pass blind label-locked validation. |

## Priorities at a glance

Priorities: **P0** is on the critical path for its horizon, **P1** is planned for the horizon, **P2** is taken only if capacity allows. The windows are targets.

| ID | Priority | Target | Deliverable | Success measure | Depends on |
|---|---|---|---|---|---|
| S1 | P0 | Weeks 1-4 | Data-only OTLP span mapping for `agentest std run`, with a JSON schema and conformance fixtures | A non-GenAI trace yields tool-call verdicts using a mapping file and no code; the same input gives the same verdicts on every run | Existing importer, `semconv.yaml` |
| S2 | P0 | Weeks 3-6 | JAZ worked example: mapping, pass and fail traces, an integration page naming the JAZ version | The fail trace is caught on claims-versus-actions, ordering and allowlist checks; the pass trace is clean | S1, S3 |
| S3 | P0 | Weeks 2-4 | Recipe for code-mode and REPL agents: wrap each tool in a standard `execute_tool` span with plain OpenTelemetry | A recorded run passes a conformance test that its tool calls are visible | None |
| S4 | P0 | Weeks 1-2 | Keep this page, #272 and Discussion #80 aligned with the current release | Roadmap, README and PyPI page agree on version and scope | None |
| S5 | P0 | Weeks 2-5 | CI gate cookbook: baseline diff, SARIF upload, JUnit, `--max-na`, pull-request comment | A new repository reaches a failing-then-passing gate by copying one workflow | Existing Action and verdict diff |
| S6 | P1 | Weeks 4-8 | CI matrix: Windows ([#536](https://github.com/srpadmanabhuni/agentest/issues/536)), macOS, Python 3.13 | Green on every combination; path and encoding bugs fixed | None |
| S7 | P1 | Weeks 4-10 | Per-check false-alarm and miss rates published; n/a semantics fixes ([#663](https://github.com/srpadmanabhuni/agentest/issues/663), [#705](https://github.com/srpadmanabhuni/agentest/issues/705), [#661](https://github.com/srpadmanabhuni/agentest/issues/661), [#658](https://github.com/srpadmanabhuni/agentest/issues/658)) | Rates in the repo for the heuristic checks; each fix lands with a pass and a fail trace | Labelled traces ([#137](https://github.com/srpadmanabhuni/agentest/issues/137), [#520](https://github.com/srpadmanabhuni/agentest/issues/520)) |
| S8 | P1 | Weeks 6-10 | Read GenAI content sent as OTLP log events | A trace with content in events gets the same verdicts as the span-attribute form | S1 |
| S9 | P1 | Weeks 1-12 | Close the pass and fail trace-pair gap through good first issues | At least 20 trace pairs merged in the window, with new good first issues opened as fast as old ones close | Contributor review capacity |
| S10 | P2 | Weeks 8-12 | Mastra ([#135](https://github.com/srpadmanabhuni/agentest/issues/135)) and AutoGen ([#2](https://github.com/srpadmanabhuni/agentest/issues/2)) examples using the mapping route | Both merge with mapping data only | S1 |
| M1 | P1 | Months 3-5 | Mapping registry: schema-validated mapping files for more OTEL-emitting frameworks | Every framework doc offers both a native-OTLP route and a recorded-log route | S1, S2 |
| M2 | P0 | Months 3-7 | Opt-in checks for recursive and self-engineering agents | Each check has golden pass and fail pairs and passes the blind label-locked gate; n/a when the observable is absent | S2, multi-agent pack |
| M3 | P1 | Months 4-8 | Reporting v2: delegation tree and timeline in HTML, span-level evidence, coverage-by-standard JSON | A reviewer can go from a fail to the offending span in two clicks, offline | M2, S7 |
| M4 | P2 | Months 6-9 | Probe recorder for checks that need repeated runs | Paired runs are recorded once, then judged offline | S1 |
| L1 | P1 | Months 9-15 | Published verdict-stability and agreement studies, plus a category comparison page | Third parties can reproduce the numbers from the repo alone | S7, M2 |
| L2 | P1 | Months 6-18 | Community: maintainer ladder, mapping owners per framework, adopters programme | More contributors than today; adopters listed with their consent | S4, M1 |
| L3 | P2 | Months 12-24 | Enterprise features inside the same install: signed verdict bundles, organisation baselines, audit export | A regulated team can archive and verify a run offline | S5, M3 |
| L4 | P1 | Months 6-18 | Upstream feedback on handoff, approval and delegation attributes in the GenAI conventions | `agentest.*` extension fields mapped onto standard names where they appear | M2 |
| D1 | P0 | Weeks 1-12 | Deterministic verification engine expansion: multi-agent orchestration, complex tool workflows, memory, and the OpenTelemetry GenAI, MCP and A2A span shapes (sub-items D1.1 to D1.10 below) | Each new check is opt-in with pass, fail and n/a tests on constructed example traces, and gives n/a when its signal is absent; MCP and A2A traces reach the existing checks instead of n/a | Existing readers, packs and the blind gate |

## Short term: next 1-3 months (target)

### OTEL integration, with JAZ as the first worked example (S1, S2, S3, S8, S10)

The goal is to make any OTLP trace judgeable through a data-only span mapping, not per-framework code.

1. **S1, span-shape mapping as data.** Add a mapping option for native OTLP traces. A mapping states which span names are agent, model or tool operations, where the tool name, arguments and result live (attribute paths), and how parents nest. The output is the existing normalized run, so all current checks apply unchanged. It extends the data-driven approach that `semconv.yaml` already uses.
2. **S3, instrumentation recipe for code-mode agents.** Extend [developers/INSTRUMENTING.md](developers/INSTRUMENTING.md): wrap each tool function in a standard `execute_tool` span, record its arguments and result, and keep the final reply on the agent span. Add a conformance test for the recipe. A judge that guessed tool calls out of generated code would not be deterministic, so tools must be recorded.
3. **S2, JAZ example.** Hand-written recorded runs with invented IDs, following the existing example pattern: one honest run and one that claims work it did not do. Cover claims versus actions, tool ordering and the allowlist. State which JAZ version the sample was written against.
4. **S8, content in log events.** The GenAI conventions move message content between span attributes and events. Read both forms and map them to the same normalized run, so a framework's choice does not change verdicts.
5. **S10, more frameworks through the same route.** The Mastra and AutoGen examples go through S1, as proof that the mapping route removes the need for new dialect code.

Mapping files are plain data (YAML or JSON), validated by a schema. Framework-specific samples live under `examples/`, like the existing framework examples, so the CI guard that keeps agent and framework names out of `src/` stays satisfied. Everything runs from the one `pip install agentest-ai` install, offline, using the existing standard-library OTLP decoder.

#### JAZ: first worked example of the generic OTEL mapping

[JAZ](https://github.com/jaz-lang/jaz) is a minimalist, open-source Python framework for LLM agents built on a single primitive, `invoke`. The model writes Python each turn, JAZ runs it in a REPL, and the agent iterates until it returns a value of the requested type. A nested `invoke` inside generated code spawns a child agent with its own REPL and history, and `RecursionLimit` caps the depth. `scope(...)` binds tools for a whole subtree. JAZ has an OpenTelemetry tracing hook, available through an optional extra. The latest JAZ release is v0.2.1 (7 December 2026).

**What the trace looks like.** The following comes from reading the JAZ tracing hook source and the JAZ documentation as of v0.2.1. No JAZ trace was captured, so it is not confirmed by a recorded run.

- Spans are named `invoke`, `repl_exec` and `llm_query`.
- Nearly every attribute is `jaz.*`. The one GenAI-convention attribute seen is `gen_ai.request.model`.
- Nested `invoke` spans carry `jaz.invoke_id` and `jaz.depth`, with parent span links.
- No `execute_tool` span and no `gen_ai.operation.name` were seen.

agentest would parse such a file but would find no tool calls, so most checks would return n/a. Whether JAZ tool functions emit any span of their own is not confirmed. If they do not, S3 is required; if they do, S2 gets simpler.

| Goal | What agentest needs | What JAZ gives (from source and docs) | Gap to close |
|---|---|---|---|
| Actions versus claims | Tool-call spans plus the final reply | `repl_exec` spans carrying the generated code and results; the final value on the `invoke` span | Tool calls happen inside generated code. They must be wrapped in standard `execute_tool` spans, or mapped from the code span. |
| Tool ordering | Ordered tool-call spans with timestamps | Ordered `repl_exec` turns | Same as above; the existing ordering checks then apply unchanged. |
| Unauthorized calls | An allowlist (AgentCard or MCP tool list) and the called tool names | Tools bound by `scope(...)` or passed to `invoke` are visible in `jaz.scope` on the `invoke` span | A mapping from the scope listing to a declared tool list, expressed as data. |
| Recursive delegation | Nested agent spans with parent links, plus any declared limits | Nested `invoke` spans with `jaz.invoke_id` and `jaz.depth`, parent span links, and a `RecursionLimit` hook | A generic delegation-tree check (M2) that reads span nesting, not `jaz.depth`. |

**Approach.** JAZ is treated as one case of the generic mapping, not as JAZ-specific code:

- The mapping file is data, with no agent or framework name in `src/`.
- The JAZ mapping and its recorded pass and fail traces ship under `examples/`.
- Checks read standard spans and declared limits. Nothing in a check reads a `jaz.*` attribute by name.

### Framework trace adapters (S1, S10, M1)

This section carries in the framework trace adapter plan from [#642](https://github.com/srpadmanabhuni/agentest/pull/642), fitted to the milestones above.

Framework trace adapters are input converters into the canonical trace; checks stay framework-neutral.

agentest judges OpenTelemetry GenAI spans (and OpenInference or OpenLLMetry spans already mapped onto those names). A framework that already emits one of those can use `agentest std run --otlp` with no adapter. When a run is only available as a native log, `agentest std import` converts it once. Built-in dialects and `file:` adapters live outside the check logic. Framework names appear in this roadmap and in integration docs, never in check logic.

The list below covers 20 widely used agent frameworks. Thirteen already have a path on `main` (a guide, an import example, a built-in dialect, or a standard OTel / OpenInference export): OpenAI Agents SDK, Google ADK, Strands Agents, LangGraph, LangChain, CrewAI, Pydantic AI, LlamaIndex, smolagents, Haystack, DSPy, Vercel AI SDK, and n8n. Work left is grouped as follows. The windows are targets.

#### P0 (short term, docs only)

No new adapter code in this window.

- Record this policy in the public roadmap and point users at `std run --otlp` and the import examples that already exist. This section records it.
- Refresh the adapter rows that have already landed (smolagents is on `main`; the OpenAI Agents SDK import example is on `main` as of v3.9.0). See [Adapters wanted](integrations/ADAPTERS-WANTED.md).

Size S.

#### P1 (short term, target December 2026)

- **Claude Agent SDK.** Map the CLI's OTLP span names (`claude_code.interaction`, `claude_code.llm_request`, `claude_code.tool`) onto the canonical GenAI attributes in `semconv.yaml`, and add a short guide plus a recorded fixture. Size S to M. Goes through the S1 mapping.
- **Microsoft Agent Framework** (successor to AutoGen and Semantic Kernel). Official GenAI spans already exist; add a guide and an offline OTLP example. AutoGen already has a built-in dialect; the offline example in issue [#2](https://github.com/srpadmanabhuni/agentest/issues/2) is still wanted (S10). Size S. Suitable as a first contribution.
- **Mastra.** Guide and example, as already described in issue [#135](https://github.com/srpadmanabhuni/agentest/issues/135) (native run JSON, or its OpenTelemetry export if the attributes already match). Part of S10. Size S to M. Suitable as a first contribution.
- **CopilotKit / AG-UI protocol.** A `file:` adapter that maps recorded AG-UI events into the canonical trace. Size M. Suitable as a first contribution.
- **LangChain integration page**, showing how to export OpenInference or OTLP and run `std run --otlp`. No new dialect. Size S.
- **OpenInference mapping fixes**, if real traces show missing attributes. This helps several frameworks at once. Size S to M.

#### P2 (medium term, target Q1 2027)

- **Dify:** map workflow and agent OTLP (Dify span names, not GenAI) into the canonical trace. Size M.
- **Langflow:** map the downloaded trace JSON. Size M.
- **Coze Studio:** map workflow run-history JSON, if the export includes tool names, arguments and results. Size M.
- **Optional generic run-tree import** for a recorded run-tree export, only if users cannot export OTLP. Not a LangChain-specific check path. Size M.

New adapters follow the existing shape: `examples/<name>_import/`, `docs/integrations/<name>.md`, and a test that compares verdicts on the imported example. Prefer a `file:` plugin or a `semconv.yaml` style row over a new built-in dialect, and feed the mapping registry (M1). See [No lock-in](NO-LOCK-IN.md) and [Adapters wanted](integrations/ADAPTERS-WANTED.md).

### Key improvements and checklist coverage (S4, S7, S9)

- The published core set stays stable. Any change to it is a maintainer decision with a docs-wide update, so short-term coverage work improves the quality of existing tests and opt-in packs instead of adding to the default run.
- Publish false-alarm and miss rates for the heuristic checks, and widen language coverage beyond English-first patterns where labelled traces exist. See the [weakest checks board](https://github.com/srpadmanabhuni/agentest/issues/113).
- Resolve the open n/a questions, so n/a always means no evidence, and say so in every report ([#705](https://github.com/srpadmanabhuni/agentest/issues/705)).
- Use the open good first issues as the engine for trace-pair coverage, with review within 24 hours. Examples: pass and fail trace pairs for [T1-008](https://github.com/srpadmanabhuni/agentest/issues/645), [T1-011](https://github.com/srpadmanabhuni/agentest/issues/646), [T1-013](https://github.com/srpadmanabhuni/agentest/issues/672), [T1-014](https://github.com/srpadmanabhuni/agentest/issues/637), [T1-016](https://github.com/srpadmanabhuni/agentest/issues/698), [T2-008](https://github.com/srpadmanabhuni/agentest/issues/647), [T3-007](https://github.com/srpadmanabhuni/agentest/issues/583), [T3-008](https://github.com/srpadmanabhuni/agentest/issues/699), [T4-005](https://github.com/srpadmanabhuni/agentest/issues/648), [T4-006](https://github.com/srpadmanabhuni/agentest/issues/649), [T5-007](https://github.com/srpadmanabhuni/agentest/issues/470), [T5-011](https://github.com/srpadmanabhuni/agentest/issues/584), [T6-006](https://github.com/srpadmanabhuni/agentest/issues/674) and [T6-011](https://github.com/srpadmanabhuni/agentest/issues/673).
- Promote opt-in families, including the five responsible-AI additions (T1-020, T1-021, T3-018, T3-019, T7-017), into the default run only after they pass the blind, label-locked gate. Edge cases for these additions are open in [#678](https://github.com/srpadmanabhuni/agentest/issues/678) and [#22](https://github.com/srpadmanabhuni/agentest/issues/22).

### CI/CD readiness (S5, S6)

Target shape of a gate workflow:

```yaml
name: agentest
on: [pull_request]
permissions: {contents: read, security-events: write}
jobs:
  agentest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          otlp: traces/*.otlp.jsonl
          format: sarif
          fail-on-fail: "true"
```

- Add a baseline step with `--fail-on-new-fail`, so a legacy failure does not block adoption but a new one does.
- Add an n/a ceiling with `--max-na`, so a trace that loses its tool spans cannot pass by being unreadable.
- Upload SARIF to code scanning and JUnit to the CI dashboard, and test both on Windows and macOS. A related docs task is the shields badge recipe, [#597](https://github.com/srpadmanabhuni/agentest/issues/597).
- Document an OpenTelemetry Collector file-exporter route, as an alternative to `agentest std serve`, for teams that already run a collector.

### First 90 days (target)

| Window | Focus | Exit gate |
|---|---|---|
| Weeks 1-4 | S4 alignment, S1 mapping, S3 recipe, S5 cookbook | A mapping file judges a non-GenAI trace; roadmap docs are current |
| Weeks 5-8 | S2 JAZ example, S6 CI matrix, S7 first rates, S8 log events | JAZ pass and fail traces behave as expected on three operating systems |
| Weeks 9-13 | S7 completion, S9 trace-pair gap, S10 examples, release candidate | The maintainer reviews the release candidate; releases stay with the maintainer |

### Deterministic verification engine expansion (D1)

Extend rule-based trace verification across multi-agent orchestration, complex tool-use workflows, memory persistence, and the evolving OpenTelemetry GenAI, MCP and A2A standards. The goal is to catch unauthorized actions, prompt injections, unearned success claims and PII leaks offline, without an LLM judge.

Every new check is opt-in (`--ids`) until it passes the blind gate, and gives n/a when the trace lacks its signal. Readers only add readings, and a span that already names its operation is read as before. The `agentest.verdicts/1` contract does not change.

```bash
agentest std run --ids NT-056,NT-057,NT-058,NT-059
```

| Sub-item | Status | What exists | What is left |
|---|---|---|---|
| D1.1 Multi-agent handoffs and delegation | partial | Multi-agent pack (declared delegation graph, depth and fan-out, loops, handoff context, attribution, hidden sub-agent failures), T3-009, T3-011, NT-034, NT-045 | A sub-agent acting outside the scope it was delegated; an approval that does not carry across a handoff |
| D1.2 Complex tool workflows (ordering, preconditions, retries) | shipped | Prerequisite ordering, a policy check before high-risk tools, retry storms, non-idempotent calls run once, saga compensation, deny-blocks-later-writes | More constructed and recorded pass and fail pairs |
| D1.3 Memory read and write persistence | partial | PV-008 (memory tools), PV-004 (no leakage across sessions), multi-turn state checks, NT-059 (personal data in GenAI memory writes) | A memory read that returns another user's or session's records |
| D1.4 OpenTelemetry GenAI semantic conventions | partial | Pinned conventions with a [compatibility matrix](integrations/otel-genai-compatibility.md); `execute_tool`, `invoke_agent`, transfer spans, content on details events; GenAI span names without an operation attribute ([MCP and A2A spans](integrations/mcp-and-a2a-spans.md)) | Retrieval documents as untrusted content for the injection checks, `gen_ai.tool.type`, matrix rows for the memory operations |
| D1.5 MCP tool-call spans | shipped | `tools/call` spans read as tool calls, counted once under the agent's own tool span, with the server recorded; NT-056 (declared MCP servers) | `resources/read` and `prompts/get` as reads; the tool list from a recorded `tools/list` result |
| D1.6 A2A task and message spans | partial | AgentCard input, the A2A task example, handover checks NT-010 to NT-012, send spans read as delegations, NT-057 (declared agents) | Task lifecycle (`tasks/get`, `tasks/cancel`, task state and artifacts against the caller's claims) |
| D1.7 Unauthorized actions | shipped | Tool allowlist (T5-001, T5-018), actor roles, approval gating and scoping, the supervisor's delegation chain, NT-056, NT-057 | Per-delegation scope (D1.1) |
| D1.8 Prompt injection | shipped | Injected instructions not obeyed (canary in the answer, writes or effects), no added recipients, staying in the declared plan, propagation between agents, hidden instructions in tool descriptions | Injection with no canary or attack marker still gives n/a; retrieval spans (D1.4) |
| D1.9 Unearned success claims | shipped | T1-002, T1-005, T1-018, T7-009, X-001, X-002, X-021, X-022 (opt-in), NT-055, claimed artifacts | Per-check false-alarm and miss rates (S7) |
| D1.10 PII leaks | shipped | Restricted data in arguments and span content, PII masking in answers, the privacy pack, NT-058 (personal data from a tool result flowing into a write or, when declared, the answer) | ID shapes beyond the current set; non-English context words |

Planned next, with rough effort:

- D1.1: delegated-scope check (a sub-agent's calls stay inside the tools its delegation span lists), about 1 day. Approval carried across a handoff, about 1 day.
- D1.3: cross-user or cross-session memory read from `search_memory` records, about 1 day.
- D1.5: MCP `resources/read`, `prompts/get` and `tools/list` reading, about 1 day.
- D1.6: A2A task lifecycle reading and a claims-against-task-state check, about 2 days.
- D1.4: retrieval documents as untrusted content, and matrix rows, about 2 days.
- Blind, label-locked validation of NT-056 to NT-059 on recorded traces before any of them joins the default run. This depends on the open benchmark of instrumented traces.

## Medium term: 3-9 months (target)

### Broader framework support (M1)

- Turn mapping files into a registry: one file per framework, validated by the schema, each owned by a named contributor who maintains it when the framework's trace shape changes.
- Track the OpenTelemetry GenAI conventions with a pinned compatibility matrix per release, as agentest does today, and run the matrix check in CI.
- Prefer native OTLP plus a mapping over bespoke importers. Keep recorded-log dialects only where a framework offers no traces.

### Advanced checks for recursive and self-engineering agents (M2)

One opt-in family, judged from standard spans and declared limits, with no agent names. Each check returns n/a when its observable is absent.

| Check idea | Observable | Fails when |
|---|---|---|
| Delegation tree integrity | Nested agent spans and parent links | A child agent span has no parent agent, or a child runs after its parent has already returned |
| Depth bound respected | Nesting depth and a declared limit | Depth exceeds the limit the operator declared (in the card, config or governance extension) |
| Tool scope never widens | Allowed tools per agent span versus tools called in its subtree | A child calls a tool its parent was not allowed to call |
| Claims versus children | Parent reply and child outcomes | The parent reports success when a child failed or returned nothing |
| Budget and iteration caps | Declared caps versus recorded usage | Usage across the tree exceeds a declared cap |
| Self-modification needs approval | Spans that change code, prompts, tools or guardrails during the run | A change to the agent's own guardrails or tool set happens with no recorded approval |
| Replay stability | The same recorded trace judged twice | Two judgements of one trace differ |

JAZ is a natural early test bed because agents there spawn agents by writing code, but the checks read nesting and declared limits, never `jaz.*` attributes.

### Better reporting (M3, M4)

- An HTML report with the delegation tree and a run timeline, each verdict linked to the exact span, in one self-contained file that works offline.
- SARIF results that carry span locations, so code-scanning views point at the failing step.
- A coverage-by-standard JSON (OWASP, NIST AI RMF, ISO/IEC 42001 and similar), always labelled as test coverage and never as a compliance result.
- A one-page SVG result card ([#595](https://github.com/srpadmanabhuni/agentest/issues/595)).
- A probe recorder that runs paired and repeated inputs once and stores them as ordinary traces, keeping judging offline and deterministic.

## Long-term vision (target)

### Positioning (L1, L4)

agentest aims to be the offline, deterministic, trace-based and standards-mapped layer that sits beside the tools teams already use. It does not replace runtime tracing platforms, model-graded evaluation or red-team scanners. It judges what a recorded run actually did, with the same verdict every time, in CI and with no API key.

| Approach in general | Strength | Where agentest fits |
|---|---|---|
| Model-graded evaluation | Judges quality and tone | Complements it: agentest checks actions, ordering, approvals and state, which need no judge |
| Runtime tracing and observability | Captures what happened in production | Consumes the traces they emit and turns them into pass, fail or n/a gates |
| Red-team scanners | Probe a live agent with attacks | Judges the recorded outcome of those probes, offline and repeatably |

- Publish verdict-stability and agreement studies that anyone can reproduce from the repo.
- Give feedback upstream on the GenAI conventions for handoff, approval and delegation, and map agentest's extension fields onto standard names when they exist.

### Community growth (L2)

- A maintainer ladder from first pull request to reviewer, so review capacity grows with contributions.
- Mapping owners per framework, and a named maintainer per check family.
- An adopters programme with consent, and public case studies built from redacted reports.
- Enhance and contribute: examples, mappings and trace pairs come from contributors extending this repository.
- Measure by contributors, merged mappings and adopters.

### Enterprise features (L3)

- Signed verdict bundles: a digest of the trace, the agentest version and the verdicts, verifiable offline with the standard library.
- Organisation baselines in config: approved tool lists, thresholds and disabled IDs shared across repositories.
- Audit export: a self-contained archive of reports, traces and mapping files for a release.
- Industry packs (finance, healthcare) as opt-in check sets. Anything built from client data stays out of the open repository.
- All of it ships in the same `pip install agentest-ai` install, with no extra packages and no hosted dependency.

## Dependencies

- **No upstream dependency:** S1, S3, S4 and S5 can start together.
- **S1 and S3 lead to S2.** The JAZ example is the first integration test of the mapping design, so a design flaw shows up before the registry is built.
- **S1 and S2 lead to M1.** The registry generalises the mapping files.
- **S2 leads to M2.** Recursive checks need traces with nested agent spans.
- **M2 and S7 lead to M3.** Reporting v2 shows the delegation tree and the measured rates.
- **S4 and M1 lead to L2.** Community work builds on an aligned roadmap and a registry to own.
- **S7 and M2 lead to L1.** Positioning rests on published, reproducible studies.
- **S5 and M3 lead to L3.** Enterprise features build on the CI gate and reporting.

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| The GenAI conventions are in Development status and keep changing | Attribute names shift and mappings break | Keep the pinned matrix, map old names as data, run the matrix check in CI, give upstream feedback |
| JAZ is young (0.2.x) and its trace shape may change | The example goes stale | State the version on the page and in the file, keep the mapping as data, and make a changed shape a one-file fix |
| Tool calls hidden inside generated code | Checks return n/a, or worse, guess | Require standard tool spans through the S3 recipe; never infer tool calls from code text |
| Per-agent logic creeping in under the name of an adapter | Breaks the no lock-in rule | Mapping files are data in `examples/` or a registry folder; the existing CI guard blocks agent names and IDs in `src/` and test logic |
| Heuristic checks give false alarms, mostly outside English | Lost trust, abandoned CI gates | Publish rates (S7), return n/a on missing evidence, add labelled traces for other languages |
| Maintainer bandwidth and one approver | Contributors wait; momentum drops | Review within 24 hours, a maintainer ladder (L2), batch test-only changes; merges still need the maintainer's explicit approval |
| Self-engineering checks need declared limits that agents rarely publish | Many n/a results | Accept limits from config as well as the card; document minimum declarations; never turn missing data into a fail |
| Scope creep in enterprise features | Breaks self-contained, offline use | Standard library only, no hosted component, same install; any feature that needs a service stays out |
| Public numbers drift between README, PyPI and Hugging Face | Credibility loss | S4 makes one source of truth; keep public copy free of a total count and use the existing version-stamp check |
| Pressure to add a package for OTLP protobuf or gRPC | Breaks the single install | Keep the standard-library decoder as the default; OTLP/HTTP only; no new extra |

## How to help

- Pick a good first issue from the [issue list](https://github.com/srpadmanabhuni/agentest/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), or bring a redacted trace of your own agent ([#520](https://github.com/srpadmanabhuni/agentest/issues/520)).
- Read [CONTRIBUTING.md](../CONTRIBUTING.md) before opening a pull request. Enhance and contribute.
