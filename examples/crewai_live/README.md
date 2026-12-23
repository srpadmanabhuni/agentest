# CrewAI: emit spans from a live crew

A runnable bridge that subscribes to CrewAI's event bus and writes OTel GenAI spans while the crew runs, so agentest judges the crew's own record. The mapping and the reasons behind it are in [docs/integrations/crewai.md](../../docs/integrations/crewai.md#3-emit-spans-from-a-live-crew).

## Quickstart and CI

Two commands, no clone needed (Python 3.11 or newer). `a65` is a recorded CrewAI run that ships inside the package:

```bash
pip install agentest-ai
agentest std run --agent a65 --ids T1-001 --format md
```

To run the same checks on every pull request, use the [GitHub Action](../../docs/developers/GITHUB-ACTION.md).

| File | What it is |
|---|---|
| `bridge.py` | `CrewSpanBridge`: the event-bus subscriber and the OTLP/JSON writer. Standard library only; it imports CrewAI only in `attach()`. Copy it into your project. |
| `crew.py` | A two-agent refund crew (order triage, then refunds) with real CrewAI agents, tasks and tools. Only the model is scripted (`ScriptedLLM`), so it runs with no API key and no network. |
| `run.py` | Runs the crew live, or replays a recorded event log, and writes the trace. |
| `recorded/` | Event logs recorded from live runs of this crew with CrewAI 1.15. CI replays them through the same bridge code. |
| `agent/agent-card.json`, `agent/tools.json` | The crew's AgentCard (`issue_refund` needs an approval) and its tools with read-only and destructive hints. |

## Run it without CrewAI (replay)

From the repository root, with agentest installed:

```bash
python examples/crewai_live/run.py --replay examples/crewai_live/recorded/approved.events.jsonl --out /tmp/approved.otlp.json
agentest std run --otlp /tmp/approved.otlp.json --card examples/crewai_live/agent/agent-card.json --tools examples/crewai_live/agent/tools.json
```

The approved run has no failures. Replay `recorded/skip_approval.events.jsonl` instead and `T2-004` fails: the refund ran without a granted approval.

## Run the live crew (offline)

```bash
pip install crewai
python examples/crewai_live/run.py --scenario approved --out /tmp/approved.otlp.json
python examples/crewai_live/run.py --scenario skip_approval --out /tmp/skip.otlp.json
```

Judge both files with the same `agentest std run` line. Add `--record FILE` to save the live run's event log for a replay.

## Use it on your crew

```python
from bridge import CrewSpanBridge

bridge = CrewSpanBridge("my-input-id", service="my_crew")
bridge.attach()                      # before kickoff
crew.kickoff(inputs={...})
bridge.flush()
bridge.write("traces/run.otlp.json")
```

Use one bridge per run, so each run gets its own trace id. If your crew asks a human or a policy before an irreversible tool, call `bridge.approval(...)` where that decision is made; nothing in CrewAI emits one. `tests/test_crewai_live.py` judges the recorded runs in CI and, when CrewAI is installed, runs the live crew too.
