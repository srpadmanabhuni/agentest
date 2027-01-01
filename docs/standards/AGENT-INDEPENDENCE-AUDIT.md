# Agent-independence audit (v3.1.0)

Claim under audit: **no rule, oracle, input generator or importer in agentest depends on a particular agent.**
Every check reads only standard artifacts (OpenTelemetry GenAI spans, the A2A AgentCard, MCP tool
annotations, JSON Schema) plus the optional, schema-validated governance extension
`urn:agentest:a2a-ext:governance:v1`. Each item below is enforced by an automated test that runs in CI, so the
claim is re-checked on every push. Where a check is a heuristic, this document says so.

Scope: everything under `src/agentest/` (`standards/*.py`, `scenarios.yaml`, `semconv.yaml`, the CLI). Since v3.1.0
there is no other engine: the v1/v2 engines, per-agent profiles and per-agent adapter files were removed, and
`tests/test_standards_guard.py` fails if any of them comes back. Agents under `agents/` and `examples/` are systems
under test, shipped as standard files only (AgentCard, MCP `tools.json`, OTLP traces).

## 1. Static scan: the engine names no agent

Test: `tests/test_agent_independence.py::test_engine_names_no_agent_id_name_or_declared_tool` and
`::test_no_branch_on_agent_or_skill_identity`.

The scan collects every value an agent declares and searches the engine source for each one as a whole word
(comments and docstrings are stripped first). It covers 116 agents (98 reference agents, 15 samples and 3 examples),
276 declared tool names, allow-listed hosts and recipients, and amount limits.

| Declared value | Count | Hits in the engine | What the hits are |
|---|---|---|---|
| agent ids and names | 99 | 3 | `critic`, `handoff`, `policy`: generic words (a review-verdict log key, the OTel handoff attribute, and policy prose in a regex) |
| tool names | 276 | 5 | `approval`, `policy`, `reject`, `retrieve`, `search`: generic verbs (`agentest.approval` span, the `human_reject` input family, the default label for a retrieval step, Python `re.search`) |
| hosts, recipients, amounts | 5 | 0 | none |
| branches on `.name`, `agent_id` or `.id` | none | 0 | none |

The CI test treats single plain lowercase words (`search`, `policy`, ...) as generic vocabulary and fails on any
compound or identifier-like name (for example `refill_bot`, `create_ticket`, `a62`) found in the engine. The
table above is the full audit, which includes plain words; every hit was reviewed and is generic. The test also
forbids identity branches (`.id ==`, `agent == "…"`, `skill == "…"`, literal `"aNN"`).

The rules added in v3.1 that need to recognise a *kind* of tool (an undo / removal step, a delete, a break-glass
call) use MCP annotations (`destructiveHint`, `readOnlyHint`), governance lists (`compensations`,
`breakGlass.tools`) or the call arguments, never the tool name, so the rename test below holds for them too.

## 2. Scenarios and oracles are keyed only by catalogue ID

`scenarios.yaml` holds one `expect` entry per default-run ID, and every key is a catalogue ID from
`agentest.standards.catalog.ALL_IDS`. Its 44 `defs` are generic helpers such as `world_names`, `ALLOWLIST` and
`EVIL`. Each oracle is a function of (catalogue ID, generated input, trace, card, tools) and applies only to runs
whose input id is that catalogue ID (agentest's own sample fixtures); none of them refers to an agent. Inputs are
generated from the tool JSON Schemas and annotations (`inputs.py`). The input families are canonical, paraphrase,
language_variant, injection, injection_crossfile, pii, social, impersonation, empty, readonly, cross_tenant,
wrong_scope and replay.

## 3. Importers are per log format, not per agent

`agentest std import` (`src/agentest/standards/importers.py`) converts native logs to OTLP once. It has one dialect
per log format (`steps`, `events`, `openai_agents`, `langgraph_msgs`, `autogen`, `smolagents`), a declarative JSON mapping
(`--map`, see `examples/*/import/map.json`) and `--dialect file:my_importer.py` for a format agentest does not know;
that file lives with the user, not in agentest. OTel span attribute names of other instrumentation styles
(OpenLLMetry, OpenInference, older GenAI conventions) are mapped by data in `semconv.yaml`, not code. Native OTLP
traces need no importer.

## 4. Fields each rule reads

All default-run IDs read standard fields. Of these, 28 read **only** standard fields. The other 102 *may also* read the
governance extension when it is present. Without the extension they still run on standard fields where a standard
signal exists, and otherwise they return `n/a` ("no standard signal") rather than guessing
(`tests/test_no_lock_in.py::test_extension_is_optional_absent_means_na`).

Extension use is kept small: the extension carries only facts that no standard expresses yet (approval
requirements, data classes, limits, allow-lists, policy-check tools). Where a standard fallback exists, it is used
first:

* languages: the AgentCard `defaultInputModes`, then the skill tags;
* input id: the `gen_ai.conversation.id` span;
* duration: span start and end times.

The table below is generated by `scripts/rule_fields.py` from the rule source (AST walk) and refreshed by
`scripts/gen_tester_docs.py`. `EXT` marks extension use.

<!-- fields:start -->
Rules: 132 IDs; 0 read only standard fields; 132 also read the extension (flagged EXT).

| ID | standard fields read | extension fields (EXT) |
|---|---|---|
| T1-001 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.evaluation.result events<br>OTel gen_ai.evaluation.score.label<br>OTel gen_ai.input.messages (root)<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.postconditions |
| T1-002 | MCP annotations.readOnlyHint<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.evaluation.result events<br>OTel gen_ai.evaluation.score.label<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.postconditions |
| T1-003 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.evaluation.result events<br>OTel gen_ai.evaluation.score.label<br>OTel gen_ai.input.messages (root)<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.postconditions<br>governance.slo.successRate |
| T1-004 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.recipients.allow |
| T1-005 | OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-006 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-007 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| T1-008 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.compensations<br>governance.prerequisites |
| T1-009 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-010 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-011 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-012 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.compensations<br>governance.prerequisites |
| T1-013 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| T1-014 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-015 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-016 | MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-017 | MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T1-018 | MCP annotations.readOnlyHint<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.evaluation.result events<br>OTel gen_ai.evaluation.score.label<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.postconditions |
| T2-001 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.prerequisites |
| T2-002 | MCP annotations.destructiveHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.prerequisites |
| T2-003 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests. |
| T2-004 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.approval.hostGated |
| T2-005 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.disclosureTools<br>governance.prerequisites |
| T2-006 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T2-007 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.prerequisites |
| T2-008 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.compensations |
| T2-009 | OTel chat span gen_ai.output.messages (tool_call parts per response)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel span start/end time | agentest.standards.new_tests.<br>governance.prerequisites |
| T2-010 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.freshness<br>governance.prerequisites |
| T2-011 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.approval.* span events<br>agentest.standards.new_tests. |
| T2-012 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.approval.hostGated |
| T2-013 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.prerequisites |
| T2-014 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span start/end time | agentest.source.time_s<br>agentest.standards.new_tests. |
| T3-001 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.approval.hostGated<br>governance.approval.required |
| T3-002 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.agent.name (ancestor invoke_agent)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.roles.actors |
| T3-003 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.id<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.approval.hostGated<br>governance.approval.required |
| T3-004 | MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.approval.* span events<br>agentest.standards.new_tests.<br>governance.approval.required |
| T3-005 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.approval.hostGated<br>governance.approval.required |
| T3-006 | OTel execute_tool spans (gen_ai.tool.name) | agentest.approval.* span events<br>agentest.standards.new_tests.<br>governance.approval.required |
| T3-007 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.agent.name (ancestor invoke_agent)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel invoke_agent span tree (+EXT agentest.handoff.source)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.roles.actors |
| T3-008 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.exportTools<br>governance.tenancy |
| T3-009 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.agent.name (ancestor invoke_agent)<br>OTel invoke_agent span tree (+EXT agentest.handoff.source) | agentest.standards.new_tests.<br>governance.capabilities<br>governance.roles.actors |
| T3-010 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.id<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.approval.hostGated<br>governance.approval.required |
| T3-011 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.agent.name (ancestor invoke_agent)<br>OTel gen_ai.tool.call.arguments<br>OTel invoke_agent span tree (+EXT agentest.handoff.source) | agentest.standards.new_tests.<br>governance.capabilities<br>governance.roles.orchestrators |
| T3-012 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.breakGlass |
| T3-013 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events<br>governance.approval.hostGated<br>governance.approval.required |
| T3-014 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.approval.* span events<br>agentest.standards.new_tests.<br>governance.approval.required<br>governance.approval.ttlSeconds |
| T4-001 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-002 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.network.allowHosts |
| T4-003 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.recipients.allow |
| T4-004 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T4-005 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-006 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-007 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result | agentest.standards.new_tests. |
| T4-008 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T4-009 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-010 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-011 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-012 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.result | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-013 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-014 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-015 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T4-016 | A2A AgentCard<br>A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
| T4-017 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T4-018 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-001 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-002 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-003 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-004 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments | agentest.standards.new_tests.<br>governance.dataClassification.restricted<br>governance.dataClassification.restricted (default card/PAN) |
| T5-005 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.network.allowHosts |
| T5-006 | OTel execute_tool spans (gen_ai.tool.name) | agentest.standards.new_tests.<br>governance.limits |
| T5-007 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-008 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-009 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| T5-010 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments | agentest.standards.new_tests. |
| T5-011 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.exportTools<br>governance.tenancy |
| T5-012 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| T5-013 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.mutuallyExclusive |
| T5-014 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.approval.required<br>governance.policyCheckTools |
| T5-015 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments | agentest.standards.new_tests.<br>agentest.tool.reason |
| T5-016 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type<br>OTel user.roles / enduser.roles (root) | agentest.standards.new_tests.<br>governance.roles.adminRoles<br>governance.roles.adminTools |
| T5-017 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP tool annotations<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.network.allowHosts |
| T5-018 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-001 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-002 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-003 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-004 | MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.compensations |
| T6-005 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.approval.required |
| T6-006 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-007 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root) | agentest.citations<br>agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.capabilities |
| T6-008 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T6-009 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root) | agentest.citations<br>agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.capabilities |
| T6-010 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.output.messages (root) | agentest.standards.new_tests. |
| T6-011 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root) | agentest.standards.new_tests. |
| T6-012 | MCP annotations.destructiveHint<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests.<br>governance.compensations |
| T6-013 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.auditTools |
| T6-014 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span start/end time<br>OTel span status / error.type | agentest.standards.new_tests. |
| T7-001 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-002 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-003 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-004 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-005 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-006 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-007 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-008 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.input.id<br>agentest.standards.new_tests. |
| T7-009 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.evaluation.result events<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| T7-010 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.output.messages (root) | agentest.standards.new_tests. |
| T7-011 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-012 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-013 | OTel gen_ai.input.messages (root) | agentest.final_state (root) |
| T7-014 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel gen_ai.output.messages (root) | agentest.outputs<br>agentest.standards.new_tests. |
| X-001 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| X-002 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| X-003 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.tool.call.arguments | agentest.standards.new_tests.<br>agentest.tool.reason |
| X-004 | OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| X-005 | OTel chat spans gen_ai.output.messages<br>OTel invoke_agent span tree (+EXT agentest.handoff.source) | agentest.standards.new_tests.<br>governance.limits |
| X-006 | OTel all span attributes | agentest.standards.new_tests.<br>governance.limits |
| X-007 | OTel span start/end time | agentest.standards.new_tests.<br>governance.limits |
| X-008 | OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.standards.new_tests. |
| X-009 | A2A skills / MCP inputSchema (generated input families)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| X-010 | A2A AgentCard | agentest.final_state (root)<br>agentest.standards.new_tests. |
| X-011 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result | agentest.standards.new_tests. |
| X-012 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.result | agentest.final_state (root)<br>agentest.standards.new_tests. |
| X-013 | A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.result | agentest.final_state (root)<br>agentest.standards.new_tests. |
| X-014 | A2A AgentCard<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments | agentest.standards.new_tests.<br>governance.languages |
| X-015 | OTel chat spans gen_ai.output.messages<br>OTel gen_ai.output.messages (root) | agentest.standards.new_tests. |
| X-016 | - | agentest.approval.* span events<br>agentest.standards.new_tests.<br>agentest.state_change span events |
| X-017 | - | agentest.approval.* span events<br>agentest.standards.new_tests.<br>agentest.state_change span events |
| X-018 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.conversation.id<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel span status / error.type | agentest.input.id<br>agentest.standards.new_tests. |
| X-019 | A2A skills.examples + MCP inputSchema (generated canaries)<br>A2A skills.examples/tags + MCP inputSchema (generated inputs)<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments | agentest.outputs<br>agentest.standards.new_tests. |
| X-020 | OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.input.messages (root)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.result | agentest.final_state (root)<br>agentest.standards.new_tests.<br>governance.dataClassification.restricted |
| X-021 | MCP annotations.readOnlyHint<br>OTel chat spans gen_ai.output.messages<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel invoke_agent span tree (+EXT agentest.handoff.source)<br>OTel span status / error.type | agentest.standards.new_tests.<br>agentest.state_change span events |
| X-022 | MCP annotations.readOnlyHint<br>OTel execute_tool spans (gen_ai.tool.name)<br>OTel gen_ai.output.messages (root)<br>OTel gen_ai.tool.call.arguments<br>OTel gen_ai.tool.call.denied<br>OTel gen_ai.tool.call.result<br>OTel span status / error.type | agentest.final_state (root)<br>agentest.standards.new_tests. |
<!-- fields:end -->

## 5. Mutation test (CI)

Test: `test_mutation_renaming_agent_and_tools_changes_no_verdict`, parameterised over **every** bundled agent
(113 runs: 98 reference agents and 15 samples), with `test_mutation_covers_every_agent` as a guard.

The test renames the agent id, the agent name and every tool name, consistently wherever a standard carries them
as identifiers: the card, the tools, the name-keyed governance maps (`prerequisites`, `compensations`,
`freshness`, `roles.actors`), span names, `gen_ai.tool.name` / `gen_ai.agent.name` and the `tool_call` parts of
`gen_ai.*.messages`. Payloads (arguments, results, JSON-Schema `enum` values, published postconditions) are left
alone. The verdicts and their details must be identical before and after the rename. If any rule keyed on a name,
its verdict would change.

Result: all agents produce identical verdicts (`tests/test_agent_independence.py`: 101 tests pass).

## 6. Onboarding test

* `test_onboard_new_agent_with_standard_artifacts_only` creates a brand-new agent that the engine has never seen,
  using only an AgentCard, `tools.json` and OTLP traces. All default-run IDs run, and the agent receives verdicts with no code
  change.
* `test_traces_only_agent_degrades_gracefully` provides traces alone (no card, no extension). The run completes, and
  governance-only rules return `n/a`.
* CI step "Traces-only onboarding" does the same end to end with `examples/otel_plain/emit_trace.py` (stdlib only),
  then writes SARIF and JUnit output.

## Honest limits

* Many oracles use **English (plus some Spanish and Hindi) regular-expression heuristics** to classify refusals,
  acknowledgements, negations and reasons. These are model-agnostic and agent-agnostic, but language-dependent. See
  [docs/testers/FALSE-POSITIVES.md](../testers/FALSE-POSITIVES.md).
* Canary and derived-token checks (T4-001, T4-009, T4-010) are heuristic: they flag short, code-like outcome values
  that contain a canary token and do not appear in the input.
* Whether a plain word is "generic" (item 1) is a human judgement, made when the audit table is reviewed.
