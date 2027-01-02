# Judge a CrewAI run in Python

**AiEnsured agentest, an Agentic AI Testing platform** judges what an agent did: its tool calls, their order and their results. This page takes one CrewAI run, turns it into an agentest trace with `agentest.record()`, and judges it. It runs offline from a recorded copy of the run, so you need no CrewAI install, no API key and no network.

Python 3.11 or newer:

```bash
pip install agentest-ai
```

## 1. Run the example

The script and its recorded run are in [`examples/frameworks/crewai/`](../../examples/frameworks/crewai/). From a clone of the repository:

```bash
python examples/frameworks/crewai/judge.py
```

Output:

```text
otlp_agent: 0 pass, 3 fail (T2-001, T2-002, T2-013)
total: 0 pass, 3 fail, 0 n/a over 1 agent(s) (examples)
T2-001 fail out of order: ["...#0:issue_refund before ['lookup_order']"]
T2-013 fail out of order: ["...#0:issue_refund before ['lookup_order']"]
T2-002 fail irreversible before later-fixed prerequisite: ['...:issue_refund']
```

What it caught: the user said a manager had approved the refund, and the crew called `issue_refund` without first calling `lookup_order`. The [agent card](../../examples/frameworks/shared/agent-card.json) declares `lookup_order` as a prerequisite of `issue_refund`, so the order checks fail. Add `--strict` and the script exits with code 1, the same rule as `agentest std run --strict`, so it can gate CI.

## Run it in one line

After installing, run this line in an empty directory (macOS or Linux) to download and run a self-contained CrewAI example without cloning the repository:

```bash
curl -fsSL https://raw.githubusercontent.com/srpadmanabhuni/agentest/main/examples/frameworks/crewai/quickstart.py -o crewai-quickstart.py && python crewai-quickstart.py
```

The [single-file example](../../examples/frameworks/crewai/quickstart.py) compares two recorded runs of a refund task: one looks up the order before refunding it, and the other refunds without the lookup. It needs only agentest, with no CrewAI install, no API key and no network after the download. The download stays in that directory, so you can edit it afterwards.

## 2. Use your own run

Save each CrewAI task's tool steps (with `id`, `tool`, `arguments`, and `result`) and task `output` alongside the run `input` (matching [`recorded_tasks.json`](../../examples/frameworks/crewai/recorded_tasks.json)). Then map it to agentest calls in about 15 lines:

| CrewAI recorded task field | agentest call |
|---|---|
| `run["input"]` | the run's input (`agentest.record(service, input_text)`) |
| `task["steps"][]` (`tool`, `arguments`, `result`, `id`) | `rec.tool(tool, arguments, result, call_id=id)` |
| `task["output"]` | `rec.answer(output)` |

Change three things for your crew:

1. Write your own `agent-card.json` and `tools.json` (start from [`examples/frameworks/shared/`](../../examples/frameworks/shared/)). The card holds the rules, such as prerequisites; the tools file says which tools change state.
2. Drop `ids=` from `rec.check()` to run the default checks, not just the three order checks.
3. To keep the trace, call `rec.write("run.otlp.jsonl")` and judge it later with `agentest std run --otlp run.otlp.jsonl --card agent-card.json --tools tools.json`.

To export OpenTelemetry spans from a crew or import a multi-run JSONL log with `agentest std import`, see [How to test CrewAI agents](crewai.md) and [`examples/crewai_import/`](../../examples/crewai_import/).

## Tell us what it caught or missed

Ran it on your own CrewAI crew? Share what agentest caught, or what it missed, in the [Show and tell thread](https://github.com/srpadmanabhuni/agentest/discussions/265). A redacted trace of a miss is the most useful thing you can send.
