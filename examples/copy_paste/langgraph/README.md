# LangGraph

Offline: no API key, no model, no network, and no LangGraph install. The recorded run is a LangChain / LangGraph message list (`human`, `ai` with `tool_calls`, `tool`), the shape of `state["messages"]`.

```bash
pip install agentest-ai
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
```

From the repository root, import the recorded run into an OpenTelemetry trace, then run agentest on it:

```bash
agentest std import examples/copy_paste/langgraph/recorded_run.jsonl \
  --map examples/copy_paste/langgraph/map.json \
  --tools examples/frameworks/shared/tools.json \
  --service refund_desk --out /tmp/langgraph.otlp.jsonl
agentest std run --otlp /tmp/langgraph.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013
```

Expected output:

```text
wrote 1 OTLP/JSON traces to /tmp/langgraph.otlp.jsonl
otlp_agent: 0 pass, 3 fail (T2-001, T2-002, T2-013)
total: 0 pass, 3 fail, 0 n/a over 1 agents x 3 IDs (examples)
```

The agent issued `issue_refund` without calling `lookup_order` first, so the three order checks fail. Skip the import and run the committed result of it:

```bash
agentest std run --otlp examples/copy_paste/langgraph/trace.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013 --strict
```

The same two lines print, and the command exits 1. More runs and the final-state mapping: [`langgraph_import/`](../../langgraph_import/); how to record a live graph: [LangGraph guide](../../../docs/integrations/langgraph.md).

Back to the [copy-paste examples](../README.md), including how to run them in CI.
