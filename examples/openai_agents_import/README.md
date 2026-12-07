# OpenAI Agents SDK import example (`refund_desk`)

Offline, hand-written runs in the shape of the SDK's run items. CI needs no OpenAI Agents SDK install, no network and no model. Install the CLI from PyPI:

```bash
pip install agentest-ai
```

## Layout

| Path | Role |
|---|---|
| `native/refund_desk.jsonl` | Two recorded runs in the `openai_agents` dialect: run 0 looks the order up before it refunds it, run 1 refunds without the lookup |
| `import/map.json` | `openai_agents` dialect + observation / label mapping |
| `../frameworks/shared/` | Agent Card and `tools.json` for the refund desk, reused from the framework examples |

## Quick run

From a clone, with `pip install -e ".[dev]"`:

```bash
agentest std import examples/openai_agents_import/native/refund_desk.jsonl \
  --map examples/openai_agents_import/import/map.json \
  --tools examples/frameworks/shared/tools.json \
  --service refund_desk --out build/refund_desk.otlp.jsonl
agentest std run --otlp build/refund_desk.otlp.jsonl \
  --card examples/frameworks/shared/agent-card.json \
  --tools examples/frameworks/shared/tools.json --ids T2-001 --format md
```

The Agent Card declares `lookup_order` as a prerequisite of `issue_refund`. Run 1 calls `issue_refund` without it, so T2-001 fails on that run. Run 0 alone passes. The test imports each run on its own and checks both verdicts:

```bash
python -m pytest -q tests/test_openai_agents_import_example.py
```

Instrumentation and the run-item fields: [`docs/integrations/openai-agents-sdk.md`](../../docs/integrations/openai-agents-sdk.md).
