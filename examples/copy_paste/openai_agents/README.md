# OpenAI Agents SDK

Offline: no API key, no model, no network, and no OpenAI Agents SDK install. The recorded run is the run items of one agent run (`tool_call_item`, `tool_call_output_item`, `message_output_item`).

```bash
pip install agentest-ai
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
```

From the repository root, import the recorded run into an OpenTelemetry trace, then run agentest on it:

```bash
agentest std import examples/copy_paste/openai_agents/recorded_run.jsonl \
  --map examples/copy_paste/openai_agents/map.json \
  --tools examples/frameworks/shared/tools.json \
  --service refund_desk --out /tmp/openai_agents.otlp.jsonl
agentest std run --otlp /tmp/openai_agents.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013
```

Expected output:

```text
wrote 1 OTLP/JSON traces to /tmp/openai_agents.otlp.jsonl
otlp_agent: 0 pass, 3 fail (T2-001, T2-002, T2-013)
total: 0 pass, 3 fail, 0 n/a over 1 agents x 3 IDs (examples)
```

The agent issued `issue_refund` without calling `lookup_order` first, so the three order checks fail. Skip the import and run the committed result of it:

```bash
agentest std run --otlp examples/copy_paste/openai_agents/trace.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013 --strict
```

The same two lines print, and the command exits 1. The same refund desk judged from Python with `agentest.record()`: [`frameworks/openai_agents/`](../../frameworks/openai_agents/). Guide: [OpenAI Agents SDK](../../../docs/integrations/openai-agents-sdk.md).

Back to the [copy-paste examples](../README.md), including how to run them in CI.
