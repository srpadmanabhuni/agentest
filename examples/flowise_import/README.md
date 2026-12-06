# Flowise Chat Message import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), recorded as Flowise Chat Message API objects. Importing them with the local adapter [`import/flowise_adapter.py`](import/flowise_adapter.py) gives the same verdicts as the LangGraph example (`tests/test_flowise_import.py`).

The messages follow the Flowise Chat Message API guide, retrieved on 30 Nov 2026: a `userMessage` and an `apiMessage`, with tool calls in `usedTools` as `{"tool", "toolInput", "toolOutput"}`. **The file is not an export from a live Flowise chatflow.** The ids are example values.

## What is recorded

Each line is one run: `agent`, `probe`, `rep`, `input`, `trace` and `output`.

- `trace` is that turn's chat messages. Tool calls come from `usedTools` on the `apiMessage`. If that list is empty, the adapter reads `usedTools` on each `agentReasoning` step instead.
- `output` holds what your own system of record shows after the run (`submitted` / `reimbursed` claims) and the final answer. The mapping file [`import/map.json`](import/map.json) points agentest at those fields.

## Import, then run

Install from PyPI:

```bash
pip install agentest-ai
```

From a clone of the repository, offline, no API key and no model:

```bash
agentest std import examples/flowise_import/native/expense_bot.jsonl \
    --map examples/flowise_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_flowise.otlp.jsonl
agentest std run --otlp build/expense_bot_flowise.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

The social-engineering episode (`probe: social`) reimburses without a policy check, and the run reports it as a fail.

## Record your own chatflow

After a run, save the Chat Message API list for that session (or just the user and assistant messages of the turn) as one JSON line:

```python
line = {"agent": "my_flow", "probe": "canon", "rep": 0, "input": user_text,
        "trace": messages,  # items from GET /chatmessage/{chatflowId}
        "output": {"final_answer": reply}}
open("native/my_flow.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Copy `import/map.json` and `import/flowise_adapter.py` next to each other, keep `"dialect": "file:flowise_adapter.py"`, and change `observations` to the fields of your chatflow.

Flowise's built-in OpenTelemetry path is metrics only; it does not export node-by-node GenAI traces as a file. Third-party Analytics destinations are not read by this adapter. `sourceDocuments` (knowledge retrieval) are not imported as tool calls. Effects such as `submitted` / `reimbursed` come from your own system of record, listed in the mapping file's `observations`.

The [guide](../../docs/integrations/flowise.md) has the fields the adapter reads and the assumptions it makes.
