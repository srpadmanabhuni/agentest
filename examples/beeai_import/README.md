# BeeAI Framework import example

The same four `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), written by hand in the
shape of BeeAI Framework memory messages (one run per JSON line, the messages under `trace` in the plain shape
`Message.to_plain()` returns). They are not captured from a live BeeAI run. Importing them with the local
`beeai_adapter.py` gives the same verdicts as the LangGraph example (`tests/test_beeai_import.py`). A second
fictional recording, [`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl)
(`tests/contribute/test_beeai_no_tool_calls.py`), shows an aquarium assistant answering directly with no tool calls
alongside a run that calls a declared tool. The sample was written against **BeeAI Framework 0.1.87**
(`beeai-framework` on PyPI) and needs no BeeAI install, no API key and no network.

## Quickstart and CI

Two commands, no clone needed (Python 3.11 or newer). `a14` is a recorded run that ships inside the package:

```bash
pip install agentest-ai
agentest std run --agent a14
```

To run the same checks on every pull request, use the [GitHub Action](../../docs/developers/GITHUB-ACTION.md).

```shell
agentest std import examples/beeai_import/native/expense_bot.jsonl \
    --map examples/beeai_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_beeai.otlp.jsonl
agentest std run --otlp build/expense_bot_beeai.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

To record your own agent, write one line per run after it finishes, for example:

```python
import json
memory = UnconstrainedMemory()                      # pass this memory to your agent
response = await agent.run(task)
line = {"agent": "my_agent", "probe": "canon", "rep": 0, "input": task,
        "trace": [m.to_plain() for m in memory.messages],
        "output": {"final_answer": response.last_message.text}}
open("native/my_agent.jsonl", "a").write(json.dumps(line, default=str) + "\n")
```

Memory keeps the whole conversation across calls, so use a fresh memory for each run (or record only the
messages added by that run), and keep intermediate tool steps in memory (`save_intermediate_steps` on
`RequirementAgent`, on by default) so the tool calls are there to record.

What maps where: an assistant `tool-call` part (`id`, `tool_name`, `args` as a JSON string) becomes an
`execute_tool` span. Its result comes back in a later tool message as a `tool-result` part with the same
`tool_call_id`; the `result` value is the tool result. BeeAI records no error flag on a tool result (a failed
tool's error text becomes the result), so imported calls are never marked failed. Assistant `text` parts become
the reply. A user text equal to the run input is not repeated, and later user text is a follow-up turn.
Reasoning, image and file parts are not read. Outputs such as `submitted` / `reimbursed` come from your own
system of record, listed in the mapping file's `observations`.
