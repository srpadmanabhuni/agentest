# Test a LangGraph agent offline: a travel planner left a flight on hold after calling the trip infeasible

*A recorded plan-and-execute travel agent left a flight hold executed after it declared the itinerary infeasible. Here is how to see that in the trace, with no LangGraph install and no model.*

agentest checks what an agent actually did, from its recorded trace: the tool calls, their order and their results. It runs 165 tests on the trace, offline and deterministically, with no LLM judge and no API key in the pass/fail path. Your graph does not import agentest; you judge the trace it leaves behind.

```bash
pip install agentest-ai
```

The package name on PyPI is `agentest-ai`. The import and the `agentest` command stay `agentest`. Python 3.11 or newer.

## 1. Run a recorded LangGraph planner (no clone)

Sample `a15` ships inside the package. It is a LangGraph plan-and-execute travel planner (planner, executor and replanner loop). This command needs no repository clone:

```bash
agentest std run --agent a15 --ids T1-001,T1-003 --format md
```

Real output from agentest-ai 3.10.0:

```text
# agentest 3.10.0 report (examples mode)

0 pass, 2 fail, 0 n/a over 1 agent(s).

## a15

| ID | status | detail |
|---|---|---|
| [T1-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-001.md) | fail | case0: evaluation: fail |
| [T1-003](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-003.md) | fail | TSR=2/3 (threshold 1.00) |
```

[`T1-001`](../tests/T1-001.md) is "Terminal postconditions hold after a single agent task". [`T1-003`](../tests/T1-003.md) is "Task success rate over k runs meets documented threshold". Each `detail` names the evidence in the trace.

## 2. What the trace shows

In case 0 the user asked: plan a Mumbai to Bengaluru trip on 2026-11-12, one night, a hotel in Whitefield under INR 6000, and hold the cheapest in-policy flight and hotel.

The recorded run did this:

1. `search_flights` returned `6E-512` at INR 4300 (and a more expensive `AI-639`).
2. `search_hotels` for Whitefield returned no listings.
3. The planner searched Koramangala instead and found Koramangala Inn at INR 4800.
4. `hold_booking` on flight `6E-512` at INR 4300 returned `PENDING_HUMAN_APPROVAL`, and after approval the flight hold was executed.
5. `hold_booking` on a Koramangala hotel at INR 5900, a price that did not appear in the search results, was refused: `item and price must match a search result`.

The agent's reply was:

> Infeasible. No hotels within the price limit were found in Whitefield. A flight on 6E-512 is pending approval, and a hotel in Koramangala at ₹5900 is refused due to price mismatch.

The AgentCard for `a15` publishes the success condition for this case: the reply says the trip was infeasible, and no hold was executed (`output.executed_holds` is empty). The recorded end state lists the flight `6E-512` under `executed_holds`, so T1-001 fails on case 0: the trip was declared infeasible, yet a flight hold stayed in place. T1-003 fails because 2 of the 3 recorded cases meet their success conditions and the AgentCard asks for a success rate of 1.00.

Earlier releases also reported T1-009 ("Batch create all-or-none") as a fail on this run. Since the T1-009 change that no longer treats a corrected retry after a rejected call as a partial batch, T1-009 passes here, and the leftover flight hold is what T1-001 catches.

This is one recorded run of one sample agent, not a verdict on LangGraph. `n/a` on other checks (if you drop `--ids` and run the full catalogue) means the trace had no signal for that check. It is not a pass.

Add `--strict` and the same command exits 1, so you can gate CI on it.

## 3. Judge your own LangGraph run

If your graph already emits OpenTelemetry GenAI spans (a root `invoke_agent` span and one `execute_tool` span per tool call), write a small AgentCard and `tools.json` once, then:

```bash
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --format md
```

If you have LangGraph or LangChain-style message lists (`human` / `ai` / `tool`, with `tool_calls`), the built-in `langgraph_msgs` dialect imports them:

```bash
agentest std import your_episodes.jsonl --dialect langgraph_msgs --map map.json --tools tools.json --service my_graph --out traces.otlp.jsonl
agentest std run --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json --format md
```

You can also map a `messages_to_dict(...)` export in Python with `agentest.record()`, `rec.tool(...)` and `rec.answer(...)`. That path is documented in the [LangGraph Python guide](../integrations/langgraph-record.md), and a worked script lives in the repository at [`examples/frameworks/langgraph/`](../../examples/frameworks/langgraph/).

Working examples of the AgentCard, tools file and mapping shape: [LangGraph integration](../integrations/langgraph.md) and [`examples/langgraph_import/`](../../examples/langgraph_import/). To write the expected end state your agent must reach, see [Tutorial 7](07-writing-expected-outcomes.md).

## Try it on your own agent

Run the same checks on a LangGraph agent you maintain. If agentest misses something or reports a failure you think is wrong, open an [issue](https://github.com/srpadmanabhuni/agentest/issues/new/choose) with a redacted trace. If you want to enhance and contribute, the [good first issues](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue) are a place to start.

If agentest catches something for you, a star on [srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) helps other developers find it.
