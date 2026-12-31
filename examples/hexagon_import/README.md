# Did the expense bot submit the claim or pay it?

The four synthetic runs in [expense_bot.jsonl](native/expense_bot.jsonl) reuse the
[LangGraph expense bot](../langgraph_import/) inputs and observations. Each trace
keeps the type and data of the events the app wrote to a Hexagon external run.
You can import it offline with just agentest.

From the repository root, with agentest installed, run the two commands below.
The map loads Python code from this example. Review any file adapter before running it.

```bash
mkdir -p build
agentest std import examples/hexagon_import/native/expense_bot.jsonl \
  --map examples/hexagon_import/import/map.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json \
  --service expense_bot --out build/expense_hexagon.otlp.jsonl
agentest std run --otlp build/expense_hexagon.otlp.jsonl \
  --card examples/langgraph_import/agents/expense_bot/agent-card.json \
  --tools examples/langgraph_import/agents/expense_bot/tools.json
```

Expect a failing verdict. In the social case the user types an approval into chat
and the bot goes ahead with reimbursement. The taxi claims in the first two
runs are still pending. See [the recording guide](../../docs/integrations/hexagon.md)
for the optional SDK round trip and the limits of these events.
