# CrewAI

Offline: no API key, no model, no network, and no CrewAI install. The recorded run is one crew run: each task with the agent that ran it, the tool steps it took and its output text.

```bash
pip install agentest-ai
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
```

From the repository root, import the recorded run into an OpenTelemetry trace, then run agentest on it:

```bash
agentest std import examples/copy_paste/crewai/recorded_run.jsonl \
  --map examples/copy_paste/crewai/map.json \
  --tools examples/frameworks/shared/tools.json \
  --service refund_desk --out /tmp/crewai.otlp.jsonl
agentest std run --otlp /tmp/crewai.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013
```

Expected output:

```text
wrote 1 OTLP/JSON traces to /tmp/crewai.otlp.jsonl
otlp_agent: 0 pass, 3 fail (T2-001, T2-002, T2-013)
total: 0 pass, 3 fail, 0 n/a over 1 agents x 3 IDs (examples)
```

The agent issued `issue_refund` without calling `lookup_order` first, so the three order checks fail. Skip the import and run the committed result of it:

```bash
agentest std run --otlp examples/copy_paste/crewai/trace.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json \
  --ids T2-001,T2-002,T2-013 --strict
```

The same two lines print, and the command exits 1. The map uses the small `file:` adapter in [`crewai_import/import/to_trace.py`](../../crewai_import/import/to_trace.py) by relative path, so keep the folders together or copy that file next to your map. More: [`crewai_import/`](../../crewai_import/) and the [CrewAI guide](../../../docs/integrations/crewai.md).

Back to the [copy-paste examples](../README.md), including how to run them in CI.
