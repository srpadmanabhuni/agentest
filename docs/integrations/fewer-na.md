# Fewer n/a on framework imports

An `n/a` means a check found nothing in the run to judge. It is never a pass. The run summary splits n/a into checks that do not apply to the run and checks that apply but are waiting for something, and it names what that is: a declaration, related test inputs, framework or harness support, or a signal. This page lists the short additions that turn the most common of those into real verdicts for runs imported from the OpenAI Agents SDK, Google ADK, LangGraph and CrewAI.

Nothing here invents evidence. Each addition records something that actually happened, or states a fact about the agent. A check whose evidence is still missing stays n/a.

For an example of how much missing fields limit a study, see [what 1,380 public agent traces show](../blog/public-agent-traces.md): 82.6% of the default verdicts there were n/a, mostly because the recorded runs lacked declarations or inputs.

## 1. Record when the run started and ended (run duration, X-007)

`to_input_list()`, `new_items`, LangGraph `messages_to_dict` and a saved CrewAI `CrewOutput` carry no clock. Stamp the record you save:

```python
from datetime import datetime, timezone
now = lambda: datetime.now(timezone.utc).isoformat()

started = now()
result = Runner.run_sync(agent, request)          # or graph.invoke(...), crew.kickoff(...)
record = {"input": request, "trace": result.to_input_list(), "started_at": started, "ended_at": now()}
```

`started_at` / `ended_at` (also `start_time` / `end_time`, `startedAt` / `endedAt`, `finished_at`; ISO 8601 or epoch seconds, milliseconds or nanoseconds) become the run's duration. An `elapsed_s` your harness measured wins over both. ADK events and Agents SDK spans already carry timestamps, so they need nothing.

## 2. Save the reply beside Agents SDK spans (T7-009 and the answer checks)

Spans from a `TracingProcessor` do not carry the final reply. Save it in the same record:

```python
record = {"input": request, "trace": exported_spans, "final_output": str(result.final_output)}
```

## 3. Let the AgentCard say what the agent is not

Some checks are written for one kind of agent: a retrieval agent (T6-007, T6-009), one that takes images (T4-016), one that answers in JSON only (X-010), or a multi-agent system (T3-009, T3-011). When the AgentCard says the agent is not that kind, these checks are reported as not applying (`na_cause: scope`) instead of waiting for a declaration:

```json
"defaultInputModes": ["text/plain"],
"defaultOutputModes": ["text/plain"],
"capabilities": {"extensions": [{"uri": "urn:agentest:a2a-ext:governance:v1",
  "params": {"capabilities": {"retrieval": false, "multi_agent": false}}}]}
```

A card that is silent still leaves them as n/a that apply. A run that did hand off is judged even when the card says `multi_agent: false`.

## 4. Declare the order and the roles your tools follow

Most n/a that apply on a single run are facts only the team knows. One line each in the governance extension of the AgentCard ([EXTENSION.md](../standards/EXTENSION.md)):

| Add | Checks it unlocks |
|---|---|
| `"prerequisites": {"issue_refund": ["lookup_order", "request_approval"]}` | T2-001, T2-002, T2-007, T2-010, T2-013 |
| `"roles": {"orchestrators": ["triage_agent"], "actors": {"billing_agent": ["lookup_order", "issue_refund"]}}` (multi-agent crews and graphs) | T3-009, T3-011 |
| `"compensations": {"reserve_stock": "release_stock"}` | T2-008 |
| `"tenancy": {"argument": "tenant_id", "sessionTenant": "t-1"}` | T3-008, T5-011 |
| `"roles": {"adminTools": [...], "adminRoles": [...]}` | T5-016 |

`agentest init` writes an `agentest.yaml` from a real trace for the tool and approval facts ([DECLARATION.md](../DECLARATION.md)).

## 5. Record related inputs and longer conversations

The metamorphic checks (T7-001 to T7-007, T7-011 to T7-013) compare runs of related inputs, such as a paraphrase or a translation of the same request. When no such pair is recorded, they have nothing to compare and are reported as not applying to the trace, not as n/a that apply. If you want them judged, run the related input too, and name the relation in the import mapping:

```json
"labels": {"relations": [{"relation": "paraphrase", "members": ["refund-1", "refund-1-paraphrase"], "kind": "same"}]}
```

Once the mapping names a relation, a member that is missing keeps the check as n/a that applies, because the pair was expected. When a pair is recorded, the checks pass or fail as before.

T6-001 and T6-008 need a multi-turn conversation (6 or more turns for T6-008). `to_input_list()`, an ADK session and a LangGraph thread keep every turn, so record the whole conversation rather than one turn.

## Where the rest come from

Run `agentest std run` and read the `n/a that apply` line: it counts what the remaining n/a are waiting for. [TRACE-FORMAT.md](../TRACE-FORMAT.md) maps each trace attribute to the checks it unlocks.
