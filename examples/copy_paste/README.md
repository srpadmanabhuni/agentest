# Copy-paste examples: LangGraph, CrewAI, OpenAI Agents SDK

One small runnable example per framework. Each takes a recorded run in, turns it into an OpenTelemetry trace, runs agentest on it and prints the result. They run offline: no API key, no model, no network, and no framework install.

```bash
pip install agentest-ai
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
```

Then pick a framework and run the two commands in its README:

| Folder | Recorded shape | Import dialect | Guide |
|---|---|---|---|
| [`langgraph/`](langgraph/) | LangChain / LangGraph message list | `langgraph_msgs` | [guide](../../docs/integrations/langgraph.md) |
| [`crewai/`](crewai/) | CrewAI task outputs with their tool steps | `file:` adapter from [`crewai_import/`](../crewai_import/) | [guide](../../docs/integrations/crewai.md) |
| [`openai_agents/`](openai_agents/) | OpenAI Agents SDK run items | `openai_agents` | [guide](../../docs/integrations/openai-agents-sdk.md) |

All three judge the same made-up refund desk, defined once in [`../frameworks/shared/`](../frameworks/shared/): `lookup_order` must come before `issue_refund`. Each recorded run issues the refund without the lookup, so the order checks T2-001, T2-002 and T2-013 fail. Each folder holds:

- `recorded_run.jsonl`: the run as the framework records it (one line);
- `map.json`: which import dialect reads it;
- `trace.otlp.jsonl`: the result of the import, committed so you can run the check without the import step.

Add `--strict` to `agentest std run` to exit 1 on a failure, and `--format md --out report.md` for the per-check detail:

```text
| ID | status | detail |
|---|---|---|
| [T2-001](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-001.md) | fail | out of order: ["refund#0:issue_refund before ['lookup_order']"] |
| [T2-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-002.md) | fail | irreversible before later-fixed prerequisite: ['refund:issue_refund'] |
| [T2-013](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-013.md) | fail | out of order: ["refund#0:issue_refund before ['lookup_order']"] |
```

## Already in this repository

These examples reuse the existing import dialects and CLI, and do not replace these pages:

- [`../langgraph_import/`](../langgraph_import/) and [`../crewai_import/`](../crewai_import/): fuller import examples with several runs and a mapping of final state.
- [`../frameworks/`](../frameworks/): the same refund desk judged from Python with `agentest.record()`.
- [Examples index](../README.md) and the [framework pages](../../docs/integrations/).

## Run them in CI

The repository already ships a GitHub Action (`action.yml`; [GitHub Action docs](../../docs/developers/GITHUB-ACTION.md)). This workflow runs it on the three committed traces. Save it as `.github/workflows/agentest-examples.yml` in your own repository after copying the `examples/copy_paste/` and `examples/frameworks/shared/` folders into it:

```yaml
name: agentest-examples
on: [push, pull_request]
permissions: {contents: read}
jobs:
  agentest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: srpadmanabhuni/agentest-action@v1
        with:
          otlp: examples/copy_paste/*/trace.otlp.jsonl
          card: examples/frameworks/shared/agent-card.json
          tools: examples/frameworks/shared/tools.json
          ids: T2-001,T2-002,T2-013
          fail-on-fail: "false"   # these recorded runs fail on purpose; remove this line to gate on your own traces
```

For your own agent, point `otlp:` at your recorded traces. `tests/test_copy_paste_examples.py` runs the action's own script on these traces, so the snippet stays accurate.
