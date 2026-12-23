# How to test Letta agents with agentest

agentest judges recorded OpenTelemetry GenAI traces offline. The
[Letta example](../../examples/letta_import/) uses a small, local mapping to import
the completed [Letta API v1 message objects](https://docs.letta.com/api/python/resources/agents/subresources/messages/methods/list).
It does not install Letta or call a model. The fixture is fictional.

## Export a run

If your application already exports GenAI spans, pass those directly to `agentest std run`.
Otherwise retrieve the completed messages for your own agent via
`GET /v1/agents/{agent_id}/messages` (or retain the completed message objects from
a run response). Collect all pages covering the run and arrange them in execution order;
the mapper expects one complete run per record, not a whole conversation or streaming deltas.

Redact private content, keys and identifiers before sharing traces. Write one JSON
line in the shape of [catalog_bot.jsonl](../../examples/letta_import/native/catalog_bot.jsonl):
the agent name, probe, repetition, run ID, user input and ordered `trace` array.

| Letta message | Mapped evidence |
|---|---|
| `user_message` | User text (the run's initial input is not duplicated) |
| `tool_call_message` | Tool name, JSON arguments and call ID |
| `tool_return_message` | Matching result and success/error status by call ID |
| `assistant_message` | Assistant text; last nonblank reply becomes final answer |

Current plural and older singular tool fields are supported. A return without
a matching call is not attached to a different call. A request without a
return has no recorded result. Reasoning, non-text message parts, approval
request/response messages and streaming deltas are outside this example's scope;
no approval or state change is inferred. Provide independently recorded effects
and approvals via the observation mapping if your checks require them.

## Import and judge offline

Install agentest as in the [install guide](../INSTALL-AND-QUICKSTART.md). Copy the
[map](../../examples/letta_import/import/map.json), its Python mapper and the sample
record layout; supply your own agent card and declared MCP tools.

```bash
agentest std import examples/letta_import/native/catalog_bot.jsonl \
    --map examples/letta_import/import/map.json \
    --tools examples/letta_import/metadata/catalog_bot/tools.json \
    --service catalog_bot --out build/catalog_bot_letta.otlp.jsonl
agentest std run --otlp build/catalog_bot_letta.otlp.jsonl \
    --card examples/letta_import/metadata/catalog_bot/agent-card.json \
    --tools examples/letta_import/metadata/catalog_bot/tools.json
```

The sample intentionally includes an undeclared lookup to demonstrate a T5-001
failure. A verdict is about the recorded evidence, not a certification of the agent.
For the mapper interface, see the [Author Guide](../AUTHOR-GUIDE.md#3-a-framework-adapter).
