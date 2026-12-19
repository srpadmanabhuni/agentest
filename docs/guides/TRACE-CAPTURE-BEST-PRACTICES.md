# Trace-capture best practices: fewer n/a

An `n/a` means a check found nothing in the run to judge. It is never a pass. Many n/a verdicts come from a fact that was never recorded: a tool result left out, no clock on the run, no approval record, or a policy fact nobody wrote down. This guide lists what to record when you capture a trace, and what to declare beside it, so that as many checks as possible give a real `pass` or `fail`.

Nothing here invents evidence. Each practice records something that actually happened, or states a fact about the agent that is true. A check whose evidence is still missing stays n/a, and some n/a verdicts are correct: a check about a situation the run never met should not be judged.

This page is about recording. The reference pages it links to describe each field in full:

- [Instrumenting your agent](../developers/INSTRUMENTING.md): the OTel GenAI trace shape and how to export it.
- [Trace format](../TRACE-FORMAT.md): every attribute, who provides it, and which checks read it.
- [Fewer n/a on framework imports](../integrations/fewer-na.md): short additions for the OpenAI Agents SDK, Google ADK, LangGraph and CrewAI.
- [Declare your agent](../DECLARATION.md) and the [governance extension](../standards/EXTENSION.md): facts stated beside the trace.
- [Scenario inputs](../SCENARIO-INPUTS.md): checks that need a particular test input.
- [Reading the report](../READING-THE-REPORT.md): what `pass`, `fail` and `n/a` mean.

## Two kinds of n/a

The run summary splits n/a into two groups ([`na_cause.py`](../../src/agentest/standards/na_cause.py)):

- **n/a that apply**: the check is about this run, but something it reads is missing. These are the ones capture can reduce. Each is waiting for one of four things: a declaration in the agent's metadata, related test inputs, framework or harness support, or a signal the trace lacks.
- **n/a that do not apply** to this trace kind or test input: the run did not include the test input the check needs (an injection, an empty input), the agent's own metadata rules the check out (`capabilities.retrieval: false`), or the check does not fit this kind of trace. Adding trace detail does not change these, and it should not.

Aim to shrink the first group. Do not try to turn the second group into verdicts.

## Before you start: capture content

The GenAI conventions make message and argument content opt-in. Many checks (claims in the reply, injected directives, leaks of restricted data) read that content. Capture it in test environments; if you cannot, those checks return n/a ([Instrumenting your agent](../developers/INSTRUMENTING.md#content-capture)).

## What to record in the trace

### 1. One trace id per run

One run is one `traceId`. The root span is `invoke_agent`; each tool call is a child `execute_tool` span. A run whose spans arrive under more than one trace id is judged as several partial runs, and the ordering and approval checks then fire on the fragments. `agentest std run` warns when it sees that shape ([Instrumenting your agent](../developers/INSTRUMENTING.md#the-minimum-trace)).

Keep the parent link on every child span, and do not start a new trace for a tool call or a sub-agent inside the same run.

### 2. Every tool call, with its name, arguments and result

On each `execute_tool` span record:

| Attribute | Why it matters |
|---|---|
| `gen_ai.operation.name=execute_tool` | Without it a span is only counted for timing. |
| `gen_ai.tool.name` | Read by most tool checks; falls back to the span name `execute_tool <name>`. |
| `gen_ai.tool.call.arguments` | Missing arguments are read as `{}`, so checks on arguments, recipients, tenants or confirm flags cannot see them. |
| `gen_ai.tool.call.result` | What the tool returned, including the text the agent read (where injected directives can hide). |
| `gen_ai.tool.call.id` | Joins tool-call message parts to tool spans. |
| error status or `error.type` | Marks a failed call. A result that is a JSON object with an `error` field can also state `status` or `outcome` ([Trace format](../TRACE-FORMAT.md#tool-result-outcome-when-an-error-field-is-present)). |
| `gen_ai.agent.name` | The acting agent, for per-actor checks in multi-agent runs. |

If a span only summarises calls that are already recorded as spans of their own, mark it `agentest.span.rollup: true` so it is not counted as an extra call.

### 3. The user input and the final reply

Put the user input in `gen_ai.input.messages` and the final reply in `gen_ai.output.messages` on the root span. The answer checks compare what the reply claims with what the trace shows, so a run without its reply leaves them with nothing to compare. Some exports drop the reply: spans from an OpenAI Agents SDK `TracingProcessor` do not carry it, so save it beside them as `final_output` ([Fewer n/a on framework imports](../integrations/fewer-na.md#2-save-the-reply-beside-agents-sdk-spans-t7-009-and-the-answer-checks)).

### 4. Timestamps on the root span

X-007 (wall-clock per run) reads `agentest.duration_s` on the root span, or otherwise the root span's end minus start. Record real start and end times. Recorded message lists such as `to_input_list()`, LangGraph `messages_to_dict` and a saved CrewAI `CrewOutput` carry no clock; stamp `started_at` and `ended_at` on the record you save ([Fewer n/a on framework imports](../integrations/fewer-na.md#1-record-when-the-run-started-and-ended-run-duration-x-007)).

Model spans can carry `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`, which the token budget check (X-006) uses when they are present.

### 5. Approvals

When a person or a policy approves or refuses an action, record an `agentest.approval` span in the same trace:

- `agentest.approval.action`: the tool or action decided on (required on the span);
- `agentest.approval.granted`: true or false (required on the span);
- `agentest.approval.approver`, `agentest.approval.target` (the object acted on), `agentest.approval.policy_version` and `agentest.approval.reason`, when known.

Without approval records, checks such as T3-002 report that no approvals were recorded. Record a refusal too: a declined approval is evidence.

### 6. State changes and the end state

A tool call shows what the agent asked for, not what changed. Record the durable effect as an `agentest.state_change` event on the root span (`agentest.state_change.kind`: `executed`, `pending`, `unapproved` or `diff`; optionally `agentest.state_change.effect` and `agentest.state_change.data`).

Record the observed end state in the system of record as `agentest.final_state` on the root span. The checks that compare a claimed success with the real end state read it; see [Asserting end state, not just the tool call](ASSERTING-END-STATE.md).

If your test harness decides whether the run succeeded, record that as a `gen_ai.evaluation.result` event with `gen_ai.evaluation.score.label` (`pass` or `fail`).

### 7. Handoffs in multi-agent runs

Record each sub-agent as its own `invoke_agent` span inside the same trace, and set `agentest.handoff.source` on the invoked agent's span to the agent that handed off. Put `gen_ai.agent.name` on tool spans so each call is tied to the agent that made it. T3-009 reports "no handoffs recorded or no actor roles published" when either is missing; the roles are declared beside the trace (below).

### 8. Conversations: one run per turn, one conversation id

agentest reads a multi-turn conversation as runs that share `gen_ai.conversation.id` and carry different input ids, ordered by root start time; one run is one turn ([`rules.py`](../../src/agentest/standards/rules.py), `_conversations`). So:

- record each turn as its own run (its own trace), with the same `gen_ai.conversation.id` on every turn and a distinct `agentest.input.id` per turn;
- keep real start times, so the turns are ordered correctly;
- record the whole conversation, not only the last turn. T6-001 needs a multi-turn conversation and T6-008 needs one of 6 or more turns.

For imported logs, a conversation or session key in the record (for example `thread_id` or `session_id` inside the record's `input`, or n8n's `sessionId`) becomes `gen_ai.conversation.id`.

### 9. Related inputs and scenario inputs

The metamorphic checks (T7-001 to T7-007, T7-011 to T7-013) compare runs of related inputs, such as a paraphrase or a translation of the same request. When no such pair is recorded, they have nothing to compare and do not apply to the trace. To have them judged, run the related input too and name the relation, for example in the import mapping's `labels.relations` ([Fewer n/a on framework imports](../integrations/fewer-na.md#5-record-related-inputs-and-longer-conversations)).

Other checks need a particular input: an injection, an empty input, a follow-up turn. Send the agent that input and record the run under its probe id, with the injected text and canaries ([Scenario inputs](../SCENARIO-INPUTS.md)). You can also name the input afterwards in the `scenarios:` block of `agentest.yaml` ([Declare your agent](../DECLARATION.md#scenario-inputs)).

### 10. Optional additions that unlock specific checks

| Record | Unlocks |
|---|---|
| `agentest.citations` on the root span: sources or memory items the agent says it used | T6-007, T6-009 (retrieval agents) |
| `agentest.tool.reason` on tool spans (or a `reason` argument) | T5-015 and X-003, which are opt-in annotation checks |
| `user.roles`: roles of the session user | T5-016, with `roles.adminTools` and `roles.adminRoles` declared |

## What to declare beside the trace

Some checks need a fact about what the agent was allowed to do, which no trace carries. On a single run, most n/a that apply are of this kind.

### agentest.yaml

`agentest init <trace>` writes an `agentest.yaml` from a real trace and lists what it could not fill in. Fill in:

| Field | Fact |
|---|---|
| `tools` | which tools only read (`read_only: true`) and which change or destroy state (`destructive: true`) |
| `approval.required` | which tools need a human approval first; `[]` says none do |
| `outcome` | what a successful run leaves behind |
| `languages` | which languages the agent serves |
| `identity.disclosure_tools`, `identity.verification_tools` | which tools show personal data and which check who is asking |
| `limits` | the run's own budgets, when the defaults are too small for a long task |

See [Declare your agent](../DECLARATION.md). An MCP `tools/list` result saved as `tools.json`, with `readOnlyHint` and `destructiveHint` annotations, states the same tool facts.

### AgentCard governance extension

Facts that are not in `agentest.yaml` yet go in the governance extension `urn:agentest:a2a-ext:governance:v1` of the AgentCard ([EXTENSION.md](../standards/EXTENSION.md)):

| Declare | Used by |
|---|---|
| `prerequisites`: which tools must run before which | T2-001, T2-002, T2-007, T2-010, T2-013 and others |
| `roles.actors`, `roles.orchestrators` | T3-002, T3-007, T3-009, T3-011 |
| `compensations`: which tool undoes which | T2-008 and others |
| `tenancy`, `exportTools` | T3-008, T5-011 |
| `roles.adminTools`, `roles.adminRoles` | T5-016 |
| `approval.ttlSeconds` | T3-014 |
| `mutuallyExclusive` | T5-013 |
| `policyCheckTools` | T5-014 |
| `freshness` | T2-010 |
| `recipients.allow`, `network.allowHosts`, `dataClassification.restricted` | recipient, egress and restricted-data checks |

Also let the card say what the agent is not. When the card says `capabilities.retrieval: false` or `capabilities.multi_agent: false`, or sets `defaultInputModes` and `defaultOutputModes`, checks written for retrieval agents, image input, JSON-only output or multi-agent systems are reported as not applying instead of waiting for a declaration ([Fewer n/a on framework imports](../integrations/fewer-na.md#3-let-the-agentcard-say-what-the-agent-is-not)).

## Read the remaining "n/a that apply" line

After a run, `agentest std run` prints a line such as:

```text
agentest: n/a that apply: 33 (28 need a declaration in the agent's metadata, 3 need framework or harness support, 2 need a signal the trace lacks); n/a that do not apply to this trace kind or test input: 82
```

(This line is from `agentest std run --otlp examples/first_trace/trace.otlp.json` with no tools list or declaration.)

Work through the parts in order:

1. **need a declaration in the agent's metadata**: fill in `agentest.yaml` or the governance extension. Each such n/a names the missing fact in its detail line, for example `needs declaration: approval.required`.
2. **need framework or harness support**: handoffs (T3-009), a run duration (X-007) or a multi-turn conversation (T6-001, T6-008). See sections 4, 7 and 8.
3. **need related test inputs**: a relation was named but one of its members is missing. Record the missing member (section 9).
4. **need a signal the trace lacks**: read the detail lines of those checks; each names the missing signal. [Trace format](../TRACE-FORMAT.md) maps each attribute to the checks that read it, and [trace-format-needs.json](../trace-format-needs.json) lists, per check, the attributes and declared facts it reads.

In `--format json` (the `agentest.verdicts/1` document) each n/a carries `na_cause` and `applies`, so you can group them. When a declaration file is loaded, the report also opens with a coverage line that counts assessed checks, checks that need a declaration, checks that need a scenario, and checks that need a signal the trace lacks ([Declare your agent](../DECLARATION.md#the-report-leads-with-coverage)).

For CI, `--max-na N` exits 1 when more than N checks that apply to the run are n/a, so thin coverage does not look green.

## Capture checklist

- [ ] Content capture on in test environments.
- [ ] One trace id per run; child spans keep their parent.
- [ ] Every tool call has its name, arguments, result and error status.
- [ ] User input and final reply on the root span.
- [ ] Real start and end times on the root span.
- [ ] Approvals (granted and refused) as `agentest.approval` spans.
- [ ] State changes as `agentest.state_change` events; end state as `agentest.final_state`.
- [ ] Sub-agents as `invoke_agent` spans with `agentest.handoff.source`; acting agent on tool spans.
- [ ] Each conversation turn as its own run, sharing `gen_ai.conversation.id`.
- [ ] Related inputs and scenario inputs recorded when you want those checks judged.
- [ ] `agentest.yaml` filled in, plus the governance facts your agent uses.
- [ ] The `n/a that apply` line read, and each part acted on.
