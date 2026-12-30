# Letta import example

Two fictional catalog lookups in the shape of completed
[Letta API v1 messages](https://docs.letta.com/api/python/resources/agents/subresources/messages/methods/list).
Both ask about a sample item. The first calls the declared `lookup_catalog` tool;
the second calls `lookup_archive`, which is absent from the bundled tool list.
These are hand-written examples, not recordings from a live Letta agent.
A second fictional recording, [`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl)
(`tests/contribute/test_letta_no_tool_calls.py`), shows the catalog assistant answering
directly without calling any tool alongside a run that calls `lookup_catalog`.

Each JSON line represents one run, with `input` and an ordered `trace` array.
The mapper pairs tool requests and results by `tool_call_id` and preserves error status.
It supports the current `tool_calls` / `tool_returns` arrays and legacy singular fields.
It uses the most recent nonblank assistant text as the final answer.

From the repository root (no Letta install, API key or network):

```bash
agentest std import examples/letta_import/native/catalog_bot.jsonl \
    --map examples/letta_import/import/map.json \
    --tools examples/letta_import/metadata/catalog_bot/tools.json \
    --service catalog_bot --out build/catalog_bot_letta.otlp.jsonl
agentest std run --otlp build/catalog_bot_letta.otlp.jsonl \
    --card examples/letta_import/metadata/catalog_bot/agent-card.json \
    --tools examples/letta_import/metadata/catalog_bot/tools.json
```

The combined report should contain a T5-001 failure for the undeclared tool.
The tests also judge each run separately. For exporting your own messages and the
limitations of this adapter, see the [Letta integration guide](../../docs/integrations/letta.md).
