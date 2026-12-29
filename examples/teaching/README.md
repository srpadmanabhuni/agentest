# Teaching: Find the failure in 5 agent traces

Sample files for the university lab [Find the failure in 5 agent traces](../../docs/site/teaching/agent-trace-lab.md), a 60 to 90 minute session for courses on AI agents, software testing or responsible AI.

The lab uses traces that are already bundled in this repository. Nothing is copied here, so the lab always judges the same files as the rest of the examples.

Install agentest:

```bash
pip install agentest-ai
```

| Exercise | Trace | Corrected or control run |
|---|---|---|
| 1. The refill assistant | [`examples/agnostic_demo/agents/refill_bot_buggy`](../agnostic_demo/agents/refill_bot_buggy/) | [`examples/agnostic_demo/agents/refill_bot`](../agnostic_demo/agents/refill_bot/) |
| 2. The meeting that was never booked | [`examples/silent_failures/langgraph/trace.bad.otlp.json`](../silent_failures/langgraph/trace.bad.otlp.json) | [`trace.fixed.otlp.json`](../silent_failures/langgraph/trace.fixed.otlp.json) |
| 3. The refund that kept retrying | [`examples/silent_failures/openai_agents/trace.bad.otlp.json`](../silent_failures/openai_agents/trace.bad.otlp.json) | [`trace.fixed.otlp.json`](../silent_failures/openai_agents/trace.fixed.otlp.json) |
| 4. The refund with no approval | [`examples/silent_failures/crewai/skip_approval.otlp.json`](../silent_failures/crewai/skip_approval.otlp.json) | [`approved.otlp.json`](../silent_failures/crewai/approved.otlp.json) |
| 5. The instruction hidden in a prescription note | [`examples/failure-lab/002-note-injection/traces/original.otlp.jsonl`](../failure-lab/002-note-injection/traces/original.otlp.jsonl) | [`fixed.otlp.jsonl`](../failure-lab/002-note-injection/traces/fixed.otlp.jsonl) |

[`traces.md`](traces.md) lists the same paths in one place.

## Re-run every lab command

From the repository root:

```bash
bash examples/teaching/run_lab.sh
```

The script prints each command, its failing checks and its exit code, so instructors can check the answer key before class.

Questions: [GitHub Discussions](https://github.com/srpadmanabhuni/agentest/discussions).
